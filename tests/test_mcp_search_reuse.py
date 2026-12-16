"""Retained searches share only the serial stdio runtime's read handle."""

import gc
import io
import json
import os
import sys
import weakref
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from mempalace_code import storage
from mempalace_code.mcp import dispatch, runtime
from mempalace_code.mcp.tools.search import tool_code_search, tool_search
from mempalace_code.operation_lock import OperationLock
from mempalace_code.search_scope import encode_identity


@pytest.fixture
def counts(monkeypatch, config, seeded_collection):
    monkeypatch.setattr(runtime, "_config", config)
    monkeypatch.setattr(runtime, "_store", None)
    monkeypatch.setattr(dispatch, "_active_registry", None)
    calls = Counter()
    for method in ("__init__", "_get_embedder"):
        original = getattr(storage.LanceStore, method)

        def counted(self, *args, original=original, method=method, **kwargs):
            calls[method] += 1
            return original(self, *args, **kwargs)

        monkeypatch.setattr(storage.LanceStore, method, counted)
    return calls


def _handle():
    assert isinstance(runtime._store, storage.LanceStore)
    return runtime._store


def _request(name="search", **args):
    return (
        json.dumps(
            dict(
                jsonrpc="2.0",
                id=1,
                method="tools/call",
                params=dict(name="mempalace_" + name, arguments=dict(query="JWT", **args)),
            )
        )
        + "\n"
    )


def test_full_stdio_reuses_one_read_handle_and_model(counts, monkeypatch, capsys):
    requests = [
        _request(wing="project", room="backend"),
        _request("code_search", wing="project"),
        _request(wing="missing"),
        _request(),
    ]
    monkeypatch.setattr(sys, "stdin", io.StringIO("".join(requests)))
    dispatch.main([])
    replies = [
        json.loads(json.loads(line)["result"]["content"][0]["text"])
        for line in capsys.readouterr().out.splitlines()
    ]
    assert len(replies) == 4
    assert all(replies[i]["results"] for i in (0, 1, 3))
    assert replies[2]["error"] == "unknown_wing"
    assert counts == {"__init__": 1, "_get_embedder": 1}
    assert runtime._store is runtime._search_records is None


def test_concurrent_writer_visible_without_losing_handle(counts, seeded_collection):
    with runtime._stdio_session(), ThreadPoolExecutor(max_workers=1) as writer:
        assert tool_search("fresh", wing="later")["error"] == "unknown_wing"
        assert not counts["_get_embedder"]
        assert tool_search("JWT")["results"]
        handle = _handle()
        assert handle._read_only
        assert handle._search_embedder
        writer.submit(
            seeded_collection.add,
            ids=["new"],
            documents=["fresh"],
            metadatas=[{"wing": "later", "room": "general"}],
        ).result()
        assert tool_search("fresh", wing="later")["results"][0]["id"] == "new"
        assert runtime._store is handle
        assert counts == {"__init__": 1, "_get_embedder": 1}


def test_replacement_releases_and_rebuilds_once(counts, palace_path, tmp_path):
    other = storage.open_store(str(tmp_path / "other"))
    other.add(ids=["new"], documents=["replacement"], metadatas=[{}])
    counts.clear()
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        old = weakref.ref(_handle()._embedder_handle())
        original = Path(palace_path) / "lance"
        original.rename(original.with_name("before"))
        Path(other._lance_dir).rename(original)
        for _ in range(2):
            assert [r["id"] for r in tool_search("replacement")["results"]] == ["new"]
        gc.collect()
        assert old() is None
        assert counts == {"__init__": 2, "_get_embedder": 2}


@pytest.mark.parametrize("wing", [None, "project"])
def test_record_change_requires_restart(counts, seeded_collection, wing):
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        model = weakref.ref(_handle()._embedder_handle())
        seeded_collection._require_table().replace_field_metadata(
            "vector", {storage._EMBED_MODEL_FIELD_METADATA.decode(): "other-same-dim"}
        )
        for _ in range(2):
            answer = tool_search("JWT", wing=wing)
            assert "restart" in answer["error"]
            assert "results" not in answer
            assert runtime._store is None
        gc.collect()
        assert model() is None
        assert counts["_get_embedder"] == 1


def test_failed_validation_discards_before_explicit_retry(counts, monkeypatch):
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]

        def fail(table):
            raise OSError("record unavailable")

        with monkeypatch.context() as patch:
            patch.setattr(storage, "_table_embedding_record", fail)
            answer = tool_code_search("JWT", wing="project")
            assert "record unavailable" in answer["error"]
            assert "results" not in answer
            assert runtime._store is None
            assert counts == {"__init__": 1, "_get_embedder": 1}
        for _ in range(2):
            assert tool_search("JWT")["results"]
        assert counts == {"__init__": 2, "_get_embedder": 2}


def test_model_change_still_refused_after_switching_palaces(
    counts, seeded_collection, palace_path, tmp_path, monkeypatch
):
    from types import SimpleNamespace

    other = storage.open_store(str(tmp_path / "other"))
    other.add(ids=["other"], documents=["other"], metadatas=[{}])
    alias = tmp_path / "current"
    alias.symlink_to(palace_path, target_is_directory=True)
    monkeypatch.setattr(runtime, "_config", SimpleNamespace(palace_path=str(alias)))
    counts.clear()
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        seeded_collection._require_table().replace_field_metadata(
            "vector", {storage._EMBED_MODEL_FIELD_METADATA.decode(): "other-same-dim"}
        )
        assert "restart" in tool_search("JWT")["error"]
        alias.unlink()
        alias.symlink_to(tmp_path / "other", target_is_directory=True)
        assert tool_search("other")["results"][0]["id"] == "other"
        alias.unlink()
        alias.symlink_to(palace_path, target_is_directory=True)
        assert "restart" in tool_search("JWT")["error"]
        assert runtime._store is None
        assert counts["_get_embedder"] == 2


def _call_read(tool, **arguments):
    reply = dispatch.handle_request(
        dict(
            jsonrpc="2.0",
            id=1,
            method="tools/call",
            params=dict(name="mempalace_" + tool, arguments=arguments),
        )
    )
    assert "result" in reply, reply
    return json.loads(reply["result"]["content"][0]["text"])


@pytest.mark.parametrize(
    "tool, arguments",
    [
        ("status", {}),
        ("list_wings", {}),
        ("list_rooms", {}),
        ("get_taxonomy", {}),
        ("find_tunnels", {}),
        ("graph_stats", {}),
        ("traverse", {"start_room": "backend"}),
        ("file_context", {"source_file": "auth.py"}),
        ("read", {"source_file": "auth.py", "start_line": 1, "end_line": 1}),
        ("check_duplicate", {"content": "JWT"}),
        ("diary_read", {"agent_name": "example"}),
        ("explain_subsystem", {"query": "JWT"}),
    ],
)
def test_read_tools_refuse_changed_model_and_discard(counts, seeded_collection, tool, arguments):
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        seeded_collection._require_table().replace_field_metadata(
            "vector", {storage._EMBED_MODEL_FIELD_METADATA.decode(): "other-same-dim"}
        )
        for _ in range(2):
            result = _call_read(tool, **arguments)
            assert "restart the search owner" in result["error"]
            assert runtime._store is None
        assert "restart" in tool_search("JWT")["error"]
        assert counts["_get_embedder"] == 1


@pytest.mark.parametrize("fail_at", [1, 2])
def test_status_validation_failure_drops_handle_then_recovers(counts, monkeypatch, fail_at):
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        previous = _handle()
        assert _call_read("status")["total_drawers"] == 4
        assert _handle() is previous

        original = storage._table_embedding_record
        reads = 0

        def fail(table):
            nonlocal reads
            reads += 1
            if reads < fail_at:
                return original(table)
            raise OSError("record unavailable")

        with monkeypatch.context() as patch:
            patch.setattr(storage, "_table_embedding_record", fail)
            for _ in range(2):
                assert _call_read("status") == {"error": "Model record unavailable"}
                assert runtime._store is None
        assert _call_read("status")["total_drawers"] == 4
        assert _handle() is not previous
        assert tool_search("JWT")["results"]
        assert counts == {"__init__": 3, "_get_embedder": 2}


def test_identity_gap_cannot_bypass_restart(counts, seeded_collection, monkeypatch):
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        seeded_collection._require_table().replace_field_metadata(
            "vector", {storage._EMBED_MODEL_FIELD_METADATA.decode(): "other-same-dim"}
        )
        assert "restart" in tool_search("JWT")["error"]
        # Both synthetic models are usable by the deterministic test embedder.
        monkeypatch.setattr(storage, "preflight_embed_model", lambda model: None)
        identity = runtime._table_identity
        missing = [None]
        monkeypatch.setattr(
            runtime, "_table_identity", lambda: missing.pop() if missing else identity()
        )
        result = _call_read("check_duplicate", content="JWT")
        assert "error" in result
        assert "is_duplicate" not in result
        assert runtime._store is None
        assert "restart" in _call_read("status")["error"]
        assert "restart" in tool_search("JWT")["error"]
        assert counts["_get_embedder"] == 1


def test_status_manifest_retry_never_serves_empty_stub(counts, monkeypatch):
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        previous = _handle()

        def fail_open(*args, **kwargs):
            raise OSError("manifest unavailable")

        with monkeypatch.context() as patch:
            patch.setattr(type(previous._require_db()), "open_table", fail_open)
            first = _call_read("status")
            retry = _call_read("status")
            assert retry == {"error": "Palace snapshot unavailable"}
            assert first == {"error": "Palace snapshot unavailable"}
            assert runtime._store is None
        assert _call_read("status")["total_drawers"] == 4
        assert _handle() is not previous


def test_status_fence_failure_discards_handle(counts, monkeypatch):
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        previous = _handle()

        def deny(*args, **kwargs):
            raise PermissionError("snapshot denied")

        with monkeypatch.context() as patch:
            patch.setattr(storage, "palace_snapshot_fence", deny)
            assert _call_read("status") == {"error": "Palace snapshot unavailable"}
            assert runtime._store is None
        assert _call_read("status")["total_drawers"] == 4
        assert _handle() is not previous


def test_status_second_refresh_preserves_retry_and_count(counts, monkeypatch, palace_path):
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        previous = _handle()
        reopen = previous._reopen_table
        calls = 0

        def fail_second():
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("transient manifest failure")
            return reopen()

        monkeypatch.setattr(previous, "_reopen_table", fail_second)
        result = _call_read("status")
        assert result == {
            "error": "palace changed during the call: transient manifest failure",
            "hint": runtime._RETRY_HINT,
            "total_drawers": 4,
            "palace_path": palace_path,
        }
        assert runtime._store is None
        assert _call_read("status")["total_drawers"] == 4
        assert _handle() is not previous


def test_write_upgrade_keeps_write_model_separate(counts):
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        first = _handle()
        runtime._warm_write_store()
        warm = _handle()._embedder_handle()
        assert warm is not first._embedder
        writer = runtime._get_store(create=True)
        assert isinstance(writer, storage.LanceStore)
        assert not writer._read_only
        assert writer._embedder is warm
        assert tool_search("JWT")["results"]
        assert _handle()._read_only
        assert _handle()._embedder_handle() is not warm
        assert counts["_get_embedder"] == 3


def test_maintenance_ends_warm_session(counts, tmp_path, monkeypatch):
    lock = OperationLock(tmp_path / "operation.lock")
    monkeypatch.setattr(OperationLock, "default", classmethod(lambda cls: lock))

    def requests():
        yield _request()
        assert _handle()._embedder_handle() is not None
        (tmp_path / "live-wing-migration.json").write_text("{}")
        yield _request()

    lines = requests()
    monkeypatch.setattr(dispatch, "_read_request_line", lambda stream: next(lines, ""))
    with pytest.raises(SystemExit) as exc:
        dispatch.main([])
    assert exc.value.code == os.EX_TEMPFAIL
    assert runtime._store is runtime._search_records is None
    assert counts == {"__init__": 1, "_get_embedder": 1}
    with lock.acquire_exclusive("maintenance"):
        pass


@pytest.mark.parametrize(
    "identity, error", [("", "project_unresolved"), (encode_identity("notes"), "scope_denied")]
)
def test_scoped_refusal_before_open(counts, monkeypatch, capsys, identity, error):
    monkeypatch.setattr(sys, "stdin", io.StringIO(_request(wing="project")))
    dispatch.main(["--tools=search", "--project-identity", identity])
    result = json.loads(capsys.readouterr().out)["result"]
    assert json.loads(result["content"][0]["text"]) == {
        "error": error,
        "error_code": error,
        "retryable": False,
    }
    assert not counts


def test_warm_scoped_search_reloads_narrower_ceiling(counts, tmp_path, monkeypatch, capsys):
    policy = tmp_path / "scope.json"

    def requests():
        for allowed in (["project", "notes"], ["project"]):
            policy.write_text(
                json.dumps(
                    dict(
                        version=1, related_wing_groups=[["project", "notes"]], allowed_wings=allowed
                    )
                )
            )
            yield _request()

    lines = requests()
    monkeypatch.setattr(dispatch, "_read_request_line", lambda stream: next(lines, ""))
    dispatch.main(
        [
            "--tools=search",
            "--project-identity",
            encode_identity("project"),
            "--search-scope-config",
            str(policy),
        ]
    )
    results = [
        json.loads(json.loads(line)["result"]["content"][0]["text"])["results"]
        for line in capsys.readouterr().out.splitlines()
    ]
    assert [{hit["wing"] for hit in hits} for hits in results] == [
        {"project", "notes"},
        {"project"},
    ]
    assert counts == {"__init__": 1, "_get_embedder": 1}


def test_alias_reuses_but_different_palace_and_removal_drop_handle(
    counts, palace_path, tmp_path, monkeypatch
):
    from types import SimpleNamespace

    alias = tmp_path / "alias"
    alias.symlink_to(palace_path, target_is_directory=True)
    other = tmp_path / "other"
    other.mkdir()
    (other / "lance").symlink_to(Path(palace_path) / "lance", target_is_directory=True)
    cfg = SimpleNamespace(palace_path=palace_path)
    monkeypatch.setattr(runtime, "_config", cfg)
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        cfg.palace_path = str(alias)
        assert tool_search("JWT")["results"]
        assert counts == {"__init__": 1, "_get_embedder": 1}
        cfg.palace_path = str(other)
        assert tool_search("JWT")["results"]
        assert counts == {"__init__": 2, "_get_embedder": 2}
        (other / "lance").unlink()
        assert tool_search("JWT")["error"] == "No palace found"
        assert runtime._store is None


def test_no_snapshot_fence_still_validates_record(counts, monkeypatch, seeded_collection):
    def unavailable(*args, **kwargs):
        raise storage.OperationLockUnavailable("unsupported")

    monkeypatch.setattr(storage, "palace_snapshot_fence", unavailable)
    with runtime._stdio_session():
        assert tool_search("JWT")["results"]
        seeded_collection._require_table().replace_field_metadata(
            "vector", {storage._EMBED_MODEL_FIELD_METADATA.decode(): "other-same-dim"}
        )
        assert "restart" in tool_search("JWT")["error"]
        assert counts["_get_embedder"] == 1


def test_legacy_filters_use_empty_defaults_without_migration(palace_path, config, monkeypatch):
    import lancedb
    import pyarrow as pa

    monkeypatch.setattr(runtime, "_config", config)
    monkeypatch.setattr(runtime, "_store", None)
    schema = pa.schema(
        [
            ("id", pa.string()),
            ("text", pa.string()),
            ("vector", pa.list_(pa.float32(), 384)),
            ("wing", pa.string()),
            ("room", pa.string()),
            ("source_file", pa.string()),
        ]
    )
    db = lancedb.connect(os.path.join(palace_path, "lance"))
    table = db.create_table(storage._LANCE_TABLE, schema=schema)
    table.add(
        [
            dict(
                id="old",
                text="test",
                vector=[0.0] * 384,
                wing="docs",
                room="general",
                source_file="file.py",
            )
        ]
    )
    with runtime._stdio_session():
        assert tool_code_search("test", language="python")["results"] == []
        assert tool_code_search("test", symbol_type="function")["results"] == []
        assert tool_code_search("test", symbol_name="name")["results"] == []
        assert tool_code_search("test", file_glob="*.py")["results"][0]["id"] == "old"
    assert db.open_table(storage._LANCE_TABLE).schema.names == schema.names


def test_invalid_code_arguments_leave_warm_model_alone(counts):
    with runtime._stdio_session():
        assert "supported_languages" in tool_code_search("JWT", language="invalid")
        assert not counts
        assert tool_search("JWT")["results"]
        assert "valid_symbol_types" in tool_code_search("JWT", symbol_type="invalid")
        assert tool_search("JWT")["results"]
        assert counts == {"__init__": 1, "_get_embedder": 1}
