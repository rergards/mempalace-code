"""
test_storage.py — Tests for DrawerStore aggregation and delete_wing.
"""

import logging
import os
import sys
import types
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier, Event, Lock
from typing import cast
from unittest.mock import MagicMock, patch

import pytest

from mempalace_code.backup import managed_backups_dir
from mempalace_code.storage import (
    _META_DEFAULTS,
    _META_FIELD_SPEC,
    _META_KEYS,
    DEFAULT_EMBED_MODEL,
    DrawerStore,
    LanceStore,
    OptimizeResult,
    _SentenceTransformerEmbedder,
    _sql_default_for_arrow_type,
    _target_drawer_schema,
    open_store,
    optimize_store,
)


class _ProjectedScanner:
    def __init__(self, arrow_table):
        self._arrow_table = arrow_table

    def to_table(self):
        return self._arrow_table


class _ProjectedTable:
    def __init__(self, rows, *, fail_on_columns=None, versions=None):
        import pyarrow as pa

        self.calls = []
        self.checked_out = []
        self.latest_checkouts = 0
        self.fail_on_columns = fail_on_columns or set()
        self.versions = versions or [{"version": 1}]
        self._arrow_table = pa.Table.from_pylist(rows)

    def scanner(self, *, columns):
        self.calls.append(list(columns))
        if self.fail_on_columns & set(columns):
            raise RuntimeError("missing projected column")
        return _ProjectedScanner(self._arrow_table.select(columns))

    def count_rows(self):
        return self._arrow_table.num_rows

    def head(self, limit):
        return self._arrow_table.slice(0, limit)

    def list_versions(self):
        return self.versions

    def checkout(self, version):
        self.checked_out.append(version)

    def checkout_latest(self):
        self.latest_checkouts += 1

    def to_arrow(self):
        raise AssertionError("metadata scans must use scanner(columns=...)")


class _ProjectedSearch:
    def __init__(self, table):
        self._table = table

    def select(self, columns):
        self._table.calls.append(list(columns))
        return _ProjectedSearchResult(self._table._arrow_table.select(columns))


class _ProjectedSearchResult:
    def __init__(self, arrow_table):
        self._arrow_table = arrow_table

    def to_arrow(self):
        return self._arrow_table


class _FallbackProjectedTable:
    def __init__(self, rows):
        import pyarrow as pa

        self.calls = []
        self.versions = [{"version": 1}]
        self._arrow_table = pa.Table.from_pylist(rows)

    def count_rows(self):
        return self._arrow_table.num_rows

    def head(self, limit):
        return self._arrow_table.slice(0, limit)

    def list_versions(self):
        return self.versions

    def search(self):
        return _ProjectedSearch(self)

    def to_arrow(self):
        raise AssertionError("metadata scans must use projected fallback")


def _store_with_projected_table(table):
    store = LanceStore.__new__(LanceStore)
    store._table = table
    return store


def test_ensure_embedder_preserves_buffered_cli_output(capfd, monkeypatch):
    store = LanceStore.__new__(LanceStore)
    store._embedder = None

    def load_embedder():
        sys.stdout.flush()
        sys.stderr.flush()
        return MagicMock()

    monkeypatch.setattr(store, "_get_embedder", load_embedder)

    buffered_stdout = os.fdopen(1, "w", buffering=4096, closefd=False)
    buffered_stderr = os.fdopen(2, "w", buffering=4096, closefd=False)
    raising_stdout = MagicMock(wraps=buffered_stdout)
    flush_calls = 0

    def flush_stdout():
        nonlocal flush_calls
        flush_calls += 1
        if flush_calls == 3:
            raise OSError("flush failed")
        buffered_stdout.flush()

    raising_stdout.flush.side_effect = flush_stdout
    with monkeypatch.context() as context:
        context.setattr(sys, "stdout", raising_stdout)
        context.setattr(sys, "stderr", buffered_stderr)
        sys.stdout.write("buffered stdout")
        sys.stderr.write("buffered stderr")
        with pytest.raises(OSError, match="flush failed"):
            store._ensure_embedder()
        os.write(1, b" restored stdout")
        os.write(2, b" restored stderr")
    buffered_stdout.close()
    buffered_stderr.close()

    captured = capfd.readouterr()
    assert captured.out == "buffered stdout restored stdout"
    assert captured.err == "buffered stderr restored stderr"


def test_ensure_embedder_cleans_up_partial_fd_acquisition(monkeypatch):
    store = LanceStore.__new__(LanceStore)
    store._embedder = None
    first_duplicate = 101
    duplicate_calls = 0

    def fail_second_duplicate(_descriptor):
        nonlocal duplicate_calls
        duplicate_calls += 1
        if duplicate_calls == 1:
            return first_duplicate
        raise OSError("second duplicate failed")

    close = MagicMock()
    open_devnull = MagicMock()
    monkeypatch.setattr(os, "dup", fail_second_duplicate)
    monkeypatch.setattr(os, "close", close)
    monkeypatch.setattr(os, "open", open_devnull)

    with pytest.raises(OSError, match="second duplicate failed"):
        store._ensure_embedder()

    open_devnull.assert_not_called()
    close.assert_called_once_with(first_duplicate)


class TestDeleteWing:
    def test_delete_wing(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["d1", "d2", "d3", "d4"],
            documents=[
                "doc about auth tokens",
                "doc about DB migrations",
                "doc about React",
                "doc about planning",
            ],
            metadatas=[
                {"wing": "project", "room": "backend"},
                {"wing": "project", "room": "backend"},
                {"wing": "project", "room": "frontend"},
                {"wing": "notes", "room": "planning"},
            ],
        )
        assert store.count() == 4

        deleted = store.delete_wing("project")
        assert deleted == 3
        assert store.count() == 1

        remaining = store.get(include=["metadatas"])
        assert len(remaining["ids"]) == 1
        assert remaining["metadatas"][0]["wing"] == "notes"

    def test_delete_wing_nonexistent(self, palace_path):
        store = open_store(palace_path, create=True)
        deleted = store.delete_wing("nonexistent_wing")
        assert deleted == 0
        assert store.count() == 0

    def test_delete_wing_leaves_other_wings_intact(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["w1", "w2"],
            documents=["wing alpha content", "wing beta content"],
            metadatas=[
                {"wing": "alpha", "room": "general"},
                {"wing": "beta", "room": "general"},
            ],
        )
        store.delete_wing("alpha")
        remaining = store.get(include=["metadatas"])
        assert len(remaining["ids"]) == 1
        assert remaining["metadatas"][0]["wing"] == "beta"

    def test_delete_wing_with_special_quote(self, palace_path):
        """Wing names containing single quotes should not cause errors."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["sq1"],
            documents=["some content"],
            metadatas=[{"wing": "o'brien", "room": "general"}],
        )
        # Deleting a non-existent quoted wing should not raise
        deleted = store.delete_wing("doesn't exist")
        assert deleted == 0
        # Deleting the actual quoted wing should work
        deleted = store.delete_wing("o'brien")
        assert deleted == 1
        assert store.count() == 0


class TestCountBy:
    def test_count_by_wing(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["a1", "a2", "b1"],
            documents=["alpha doc 1", "alpha doc 2", "beta doc 1"],
            metadatas=[
                {"wing": "alpha", "room": "general"},
                {"wing": "alpha", "room": "notes"},
                {"wing": "beta", "room": "general"},
            ],
        )
        result = store.count_by("wing")
        assert result == {"alpha": 2, "beta": 1}

    def test_count_by_room(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["r1", "r2", "r3"],
            documents=["backend doc", "frontend doc", "backend doc 2"],
            metadatas=[
                {"wing": "proj", "room": "backend"},
                {"wing": "proj", "room": "frontend"},
                {"wing": "proj", "room": "backend"},
            ],
        )
        result = store.count_by("room")
        assert result == {"backend": 2, "frontend": 1}

    def test_count_by_pair(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["p1", "p2", "p3", "p4"],
            documents=["doc1", "doc2", "doc3", "doc4"],
            metadatas=[
                {"wing": "alpha", "room": "backend"},
                {"wing": "alpha", "room": "backend"},
                {"wing": "alpha", "room": "frontend"},
                {"wing": "beta", "room": "general"},
            ],
        )
        result = store.count_by_pair("wing", "room")
        assert result == {
            "alpha": {"backend": 2, "frontend": 1},
            "beta": {"general": 1},
        }

    def test_count_by_empty(self, palace_path):
        store = open_store(palace_path, create=True)
        assert store.count_by("wing") == {}
        assert store.count_by_pair("wing", "room") == {}


# ── Embedder boundary: write-open should not start the embedder ────────────────


class _FakeEncodedVectors:
    def __init__(self, count):
        self._count = count

    def tolist(self):
        return [[1.0] + [0.0] * 383 for _ in range(self._count)]


def _install_fake_sentence_transformer(monkeypatch, calls, *, fail_local=False):
    class FakeSentenceTransformer:
        def __init__(self, model_name, **kwargs):
            calls.append((model_name, kwargs))
            if fail_local and kwargs.get("local_files_only"):
                raise RuntimeError("cached model incomplete")

        def encode(self, texts, **kwargs):
            return _FakeEncodedVectors(len(texts))

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        types.SimpleNamespace(SentenceTransformer=FakeSentenceTransformer),
    )


class TestSentenceTransformerEmbedderResolution:
    def test_model_loads_with_local_files_only_first(self, monkeypatch):
        calls = []
        _install_fake_sentence_transformer(monkeypatch, calls)

        embedder = _SentenceTransformerEmbedder(DEFAULT_EMBED_MODEL)

        assert calls == [
            (
                DEFAULT_EMBED_MODEL,
                {"local_files_only": True, "device": "cpu", "trust_remote_code": True},
            )
        ]
        assert embedder.ndims() == 384

    def test_uncached_model_retries_online_when_local_load_fails(self, monkeypatch):
        monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
        monkeypatch.delenv("TRANSFORMERS_OFFLINE", raising=False)
        calls = []
        _install_fake_sentence_transformer(monkeypatch, calls, fail_local=True)

        _SentenceTransformerEmbedder(DEFAULT_EMBED_MODEL)

        assert calls == [
            (
                DEFAULT_EMBED_MODEL,
                {"local_files_only": True, "device": "cpu", "trust_remote_code": True},
            ),
            (DEFAULT_EMBED_MODEL, {"device": "cpu", "trust_remote_code": True}),
        ]

    def test_explicit_offline_does_not_retry_online(self, monkeypatch):
        monkeypatch.setenv("HF_HUB_OFFLINE", "1")
        calls = []
        _install_fake_sentence_transformer(monkeypatch, calls, fail_local=True)

        with pytest.raises(RuntimeError, match="cached model incomplete"):
            _SentenceTransformerEmbedder(DEFAULT_EMBED_MODEL)

        assert calls == [
            (
                DEFAULT_EMBED_MODEL,
                {"local_files_only": True, "device": "cpu", "trust_remote_code": True},
            )
        ]

    def test_existing_local_model_path_does_not_retry_online(self, tmp_path, monkeypatch):
        model_path = tmp_path / "local-model"
        model_path.mkdir()
        calls = []
        _install_fake_sentence_transformer(monkeypatch, calls, fail_local=True)

        with pytest.raises(RuntimeError, match="cached model incomplete"):
            _SentenceTransformerEmbedder(str(model_path))

        assert calls == [
            (
                str(model_path),
                {"local_files_only": True, "device": "cpu", "trust_remote_code": True},
            )
        ]


class TestWriteOpenNoEmbedder:
    """AC-4/AC-5: existing-table write-capable opens must not initialize the embedder."""

    def test_write_open_no_embedder_delete(self, palace_path, monkeypatch):
        """get/delete/delete_wing on an existing table work when _get_embedder is blocked."""
        # Seed a palace in this process (deterministic embedder from conftest autouse).
        store = open_store(palace_path, create=True)
        store.add(
            ids=["woe_d1", "woe_d2"],
            documents=["content alpha for delete test", "content beta for wing delete"],
            metadatas=[
                {"wing": "woe_wing", "room": "general"},
                {"wing": "woe_wing", "room": "other"},
            ],
        )
        assert store.count() == 2

        # Block the embedder so any write-open that eagerly initializes it will fail.
        def _embedder_blocked(self_store):
            raise RuntimeError("_get_embedder must not be called for metadata/delete ops")

        monkeypatch.setattr(LanceStore, "_get_embedder", _embedder_blocked)

        # Re-open write-capable — must succeed without touching the embedder.
        store2 = open_store(palace_path, create=True)

        # get() must work.
        result = store2.get(ids=["woe_d1"])
        assert result["ids"] == ["woe_d1"]

        # delete() must work.
        store2.delete(ids=["woe_d1"])
        assert store2.count() == 1

        # delete_wing() must work.
        deleted = store2.delete_wing("woe_wing")
        assert deleted == 1
        assert store2.count() == 0

    def test_existing_table_add_upsert_still_embed(self, palace_path, monkeypatch):
        """add/upsert on an existing table still require the embedder."""
        # Seed a palace first (embedder unblocked during seeding).
        store = open_store(palace_path, create=True)
        store.add(
            ids=["emb_seed"],
            documents=["seed content for embedder boundary test"],
            metadatas=[{"wing": "emb_wing", "room": "general"}],
        )

        # Block embedder AFTER seeding — write-open succeeds, but add/upsert must fail.
        def _embedder_blocked(self_store):
            raise RuntimeError("embedder required for vector writes")

        monkeypatch.setattr(LanceStore, "_get_embedder", _embedder_blocked)

        store2 = open_store(palace_path, create=True)
        assert isinstance(store2, LanceStore)
        assert store2._embedder is None, "Embedder must not be initialized during write-open"

        # add() must fail because it needs to embed the document.
        with pytest.raises(RuntimeError, match="embedder required for vector writes"):
            store2.add(
                ids=["emb_new"],
                documents=["new content that requires embedding"],
                metadatas=[{"wing": "emb_wing", "room": "general"}],
            )

        # upsert() must also fail for the same reason.
        with pytest.raises(RuntimeError, match="embedder required for vector writes"):
            store2.upsert(
                ids=["emb_seed"],
                documents=["updated content requiring embedding"],
                metadatas=[{"wing": "emb_wing", "room": "general"}],
            )

    def test_upsert_missing_fragment_reopens_and_retries_once(self):
        """A stale Lance handle during upsert is retried once with a fresh table handle."""
        stale_table = _MergeInsertTable(error=RuntimeError("Not found: data/missing.lance"))
        fresh_table = _MergeInsertTable()
        store = LanceStore.__new__(LanceStore)
        store._read_only = False
        store._table = stale_table  # type: ignore[reportAttributeAccessIssue]  # reason: fault-injection fake
        store._db = _ReopenDB(table=fresh_table)  # type: ignore[reportAttributeAccessIssue]  # reason: fault-injection fake only needs open_table for this path
        store._embed = lambda docs: [[1.0] for _ in docs]  # type: ignore[method-assign]  # reason: fault-injection override of private method for test isolation

        store.upsert(["retry1"], ["retry content"], [{"wing": "w", "room": "r"}])

        assert stale_table.execute_calls == 1
        assert fresh_table.execute_calls == 1
        assert fresh_table.rows[0]["id"] == "retry1"
        assert store._table is fresh_table  # type: ignore[reportAttributeAccessIssue]  # reason: verifying private attr reassignment after reopen-on-stale-table recovery

    def test_count_by_uses_scan_projection(self):
        table = _ProjectedTable(
            [
                {"wing": "alpha", "room": "backend", "vector": [1.0]},
                {"wing": "alpha", "room": "frontend", "vector": [2.0]},
                {"wing": "beta", "room": "backend", "vector": [3.0]},
            ]
        )
        store = _store_with_projected_table(table)

        assert store.count_by("wing") == {"alpha": 2, "beta": 1}
        assert table.calls == [["wing"]]

    def test_count_by_pair_uses_scan_projection(self):
        table = _ProjectedTable(
            [
                {"wing": "alpha", "room": "backend", "vector": [1.0]},
                {"wing": "alpha", "room": "backend", "vector": [2.0]},
                {"wing": "beta", "room": "frontend", "vector": [3.0]},
            ]
        )
        store = _store_with_projected_table(table)

        assert store.count_by_pair("wing", "room") == {
            "alpha": {"backend": 2},
            "beta": {"frontend": 1},
        }
        assert table.calls == [["wing", "room"]]


class TestConcurrentLanceTableCreate:
    def test_two_fresh_writable_opens_converge_on_canonical_usable_table(
        self, palace_path, monkeypatch
    ):
        import lancedb

        original_connect = lancedb.connect
        original_get_embedder = LanceStore._get_embedder
        missing_barrier = Barrier(2)
        missing_lock = Lock()
        missing_tables = []
        embedder_lock = Lock()
        first_embedder_entered = Event()
        second_embedder_entered = Event()
        release_first_embedder = Event()
        embedder_calls = 0

        class BarrierConnection:
            def __init__(self, connection):
                self._connection = connection

            def open_table(self, name):
                try:
                    return self._connection.open_table(name)
                except Exception:
                    with missing_lock:
                        missing_tables.append(name)
                    missing_barrier.wait(timeout=10)
                    raise

            def create_table(self, name, schema=None, exist_ok=False):
                return self._connection.create_table(name, schema=schema, exist_ok=exist_ok)

        def synchronized_connect(uri, **kwargs):
            return BarrierConnection(original_connect(uri, **kwargs))

        def synchronized_get_embedder(store):
            nonlocal embedder_calls
            with embedder_lock:
                embedder_calls += 1
                call_number = embedder_calls
            if call_number == 1:
                first_embedder_entered.set()
                assert release_first_embedder.wait(timeout=10)
            else:
                second_embedder_entered.set()
            return original_get_embedder(store)

        monkeypatch.setattr(lancedb, "connect", synchronized_connect)
        monkeypatch.setattr(LanceStore, "_get_embedder", synchronized_get_embedder)

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(open_store, palace_path, create=True) for _ in range(2)]
            assert first_embedder_entered.wait(timeout=10)
            try:
                assert not second_embedder_entered.wait(timeout=0.2)
            finally:
                release_first_embedder.set()
            stores = [future.result(timeout=15) for future in futures]

        assert missing_tables == ["mempalace_drawers", "mempalace_drawers"]
        assert second_embedder_entered.is_set()
        assert embedder_calls == 2
        stores[0].add(
            ids=["concurrent_alpha"],
            documents=["alpha content from the first concurrent store"],
            metadatas=[{"wing": "concurrent", "room": "alpha"}],
        )
        stores[1].add(
            ids=["concurrent_beta"],
            documents=["beta content from the second concurrent store"],
            metadatas=[{"wing": "concurrent", "room": "beta"}],
        )

        shared = open_store(palace_path, create=False)
        stored = shared.get(include=["documents"], limit=10)
        assert set(stored["ids"]) == {"concurrent_alpha", "concurrent_beta"}
        assert set(stored["documents"]) == {
            "alpha content from the first concurrent store",
            "beta content from the second concurrent store",
        }

    def test_unrelated_create_failure_propagates_unchanged(self):
        sentinel = RuntimeError("sentinel create failure")

        class FaultConnection:
            def open_table(self, name):
                raise FileNotFoundError(name)

            def create_table(self, name, schema=None, exist_ok=False):
                assert exist_ok is True
                raise sentinel

        store = LanceStore.__new__(LanceStore)
        store._read_only = False
        store._db = FaultConnection()
        store._embedder = MagicMock()
        store._embedder.ndims.return_value = 384

        with pytest.raises(RuntimeError, match="sentinel create failure") as raised:
            store._open_or_create(create=True)  # type: ignore[reportPrivateUsage]  # reason: exact private fresh-create fault injection

        assert raised.value is sentinel


class TestGetSourceFiles:
    def test_empty_table_returns_empty_set(self, palace_path):
        store = open_store(palace_path, create=True)
        result = store.get_source_files("any_wing")
        assert result == set()

    def test_returns_files_for_wing(self, palace_path):
        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)
        store.add(
            ids=["f1", "f2", "f3"],
            documents=["content for alpha", "content for alpha 2", "content for beta"],
            metadatas=[
                {"wing": "alpha", "room": "general", "source_file": "alpha/a.py"},
                {"wing": "alpha", "room": "general", "source_file": "alpha/b.py"},
                {"wing": "beta", "room": "general", "source_file": "beta/c.py"},
            ],
        )
        result = store.get_source_files("alpha")
        assert result == {"alpha/a.py", "alpha/b.py"}

    def test_wing_filter_excludes_other_wings(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["x1"],
            documents=["some content here for test"],
            metadatas=[{"wing": "other", "room": "general", "source_file": "other/z.py"}],
        )
        result = store.get_source_files("target_wing")
        assert result == set()

    def test_returns_set_type(self, palace_path):
        store = open_store(palace_path, create=True)
        result = store.get_source_files("anything")
        assert isinstance(result, set)

    def test_get_source_files_uses_scan_projection(self):
        table = _ProjectedTable(
            [
                {"source_file": "alpha/a.py", "wing": "alpha", "vector": [1.0]},
                {"source_file": "alpha/b.py", "wing": "alpha", "vector": [2.0]},
                {"source_file": "beta/c.py", "wing": "beta", "vector": [3.0]},
            ]
        )
        store = _store_with_projected_table(table)

        assert store.get_source_files("alpha") == {"alpha/a.py", "alpha/b.py"}
        assert table.calls == [["source_file", "wing"]]


class TestMetadataScanProjection:
    def test_get_source_file_hashes_uses_scan_projection(self):
        table = _ProjectedTable(
            [
                {
                    "source_file": "alpha/a.py",
                    "source_hash": "hash-a1",
                    "wing": "alpha",
                    "vector": [1.0],
                },
                {
                    "source_file": "alpha/a.py",
                    "source_hash": "hash-a2",
                    "wing": "alpha",
                    "vector": [2.0],
                },
                {
                    "source_file": "beta/c.py",
                    "source_hash": "hash-c",
                    "wing": "beta",
                    "vector": [3.0],
                },
            ]
        )
        store = _store_with_projected_table(table)

        assert store.get_source_file_hashes("alpha") == {"alpha/a.py": "hash-a1"}
        assert table.calls == [["source_file", "source_hash", "wing"]]

    def test_get_source_file_hashes_missing_source_hash_returns_empty_dict(self):
        table = _ProjectedTable(
            [{"source_file": "alpha/a.py", "source_hash": "hash-a", "wing": "alpha"}],
            fail_on_columns={"source_hash"},
        )
        store = _store_with_projected_table(table)

        assert store.get_source_file_hashes("alpha") == {}
        assert table.calls == [["source_file", "source_hash", "wing"]]


class TestOptimize:
    def test_optimize_no_crash_on_empty_table(self, palace_path):
        store = open_store(palace_path, create=True)
        store.optimize()  # must not raise

    def test_optimize_calls_table_optimize(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["o1"],
            documents=["some content to optimize later"],
            metadatas=[{"wing": "w", "room": "r"}],
        )
        mock_table_optimize = MagicMock()
        with patch.object(store, "_table") as mock_table:
            mock_table.optimize = mock_table_optimize
            store.optimize()
        mock_table_optimize.assert_called_once()


class TestWarmup:
    def test_warmup_calls_embed(self, palace_path):
        store = open_store(palace_path, create=True)
        with patch.object(store, "_embed") as mock_embed:
            store.warmup()
        mock_embed.assert_called_once_with(["warmup"])

    def test_warmup_no_crash(self, palace_path):
        store = open_store(palace_path, create=True)
        store.warmup()  # must not raise


class TestDrawerStoreBaseDefaults:
    """Verify DrawerStore base class methods return safe defaults."""

    def test_base_get_source_files_returns_none(self):
        class _MinimalStore(DrawerStore):
            def count(self):
                return 0

            def add(self, ids, documents, metadatas):
                pass

            def upsert(self, ids, documents, metadatas):
                pass

            def get(self, ids=None, where=None, include=None, limit=10000, offset=0):
                return {}

            def query(self, query_texts, n_results=5, where=None, include=None):
                return {}

            def delete(self, ids):
                pass

            def delete_wing(self, wing):
                return 0

            def count_by(self, column):
                return {}

            def count_by_pair(self, col_a, col_b):
                return {}

        store = _MinimalStore()
        assert store.get_source_files("some_wing") is None

    def test_base_optimize_is_noop(self):
        class _MinimalStore(DrawerStore):
            def count(self):
                return 0

            def add(self, ids, documents, metadatas):
                pass

            def upsert(self, ids, documents, metadatas):
                pass

            def get(self, ids=None, where=None, include=None, limit=10000, offset=0):
                return {}

            def query(self, query_texts, n_results=5, where=None, include=None):
                return {}

            def delete(self, ids):
                pass

            def delete_wing(self, wing):
                return 0

            def count_by(self, column):
                return {}

            def count_by_pair(self, col_a, col_b):
                return {}

        store = _MinimalStore()
        store.optimize()  # must not raise

    def test_base_warmup_is_noop(self):
        class _MinimalStore(DrawerStore):
            def count(self):
                return 0

            def add(self, ids, documents, metadatas):
                pass

            def upsert(self, ids, documents, metadatas):
                pass

            def get(self, ids=None, where=None, include=None, limit=10000, offset=0):
                return {}

            def query(self, query_texts, n_results=5, where=None, include=None):
                return {}

            def delete(self, ids):
                pass

            def delete_wing(self, wing):
                return 0

            def count_by(self, column):
                return {}

            def count_by_pair(self, col_a, col_b):
                return {}

        store = _MinimalStore()
        store.warmup()  # must not raise

    def test_optimize_store_unsupported_store_returns_noop_status(self):
        """AC-3: optimize_store() on a store without safe_optimize returns ok=True, supported=False."""

        class _MinimalStore(DrawerStore):
            def count(self):
                return 0

            def add(self, ids, documents, metadatas): ...
            def upsert(self, ids, documents, metadatas): ...
            def get(self, ids=None, where=None, include=None, limit=10000, offset=0):
                return {}

            def query(self, query_texts, n_results=5, where=None, include=None):
                return {}

            def delete(self, ids): ...
            def delete_wing(self, wing):
                return 0

            def count_by(self, column):
                return {}

            def count_by_pair(self, col_a, col_b):
                return {}

        store = _MinimalStore()

        with patch.object(_MinimalStore, "optimize") as mock_opt:
            result = optimize_store(store, "/fake/path")

        assert isinstance(result, OptimizeResult)
        assert result.ok is True
        assert result.supported is False
        mock_opt.assert_called_once()


# =============================================================================
# _sql_default_for_arrow_type unit tests (AC-6)
# =============================================================================


class TestSqlDefaultForArrowType:
    def test_string_type(self):
        import pyarrow as pa

        assert _sql_default_for_arrow_type(pa.string()) == "CAST('' AS string)"

    def test_large_string_type(self):
        import pyarrow as pa

        assert _sql_default_for_arrow_type(pa.large_string()) == "CAST('' AS string)"

    def test_int32_type(self):
        import pyarrow as pa

        assert _sql_default_for_arrow_type(pa.int32()) == "0"

    def test_float32_type(self):
        import pyarrow as pa

        assert _sql_default_for_arrow_type(pa.float32()) == "0.0"

    def test_int64_type(self):
        import pyarrow as pa

        assert _sql_default_for_arrow_type(pa.int64()) == "0"

    def test_list_type_raises(self):
        import pyarrow as pa

        with pytest.raises(RuntimeError):
            _sql_default_for_arrow_type(pa.list_(pa.float32()))


# =============================================================================
# Schema migration tests (AC-5, AC-8)
# =============================================================================


class TestSchemaMigration:
    def test_migration_adds_provenance_columns(self, palace_path):
        """AC-5/AC-8: Opening a pre-CODE-INCREMENTAL palace adds the 3 new columns."""
        import lancedb
        import pyarrow as pa

        # Build an old-schema table directly (without source_hash / extractor_version /
        # chunker_strategy) to simulate a palace created before this feature.
        db = lancedb.connect(os.path.join(palace_path, "lance"))
        old_schema = pa.schema(
            [
                pa.field("id", pa.string()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), 384)),
                pa.field("wing", pa.string()),
                pa.field("room", pa.string()),
                pa.field("source_file", pa.string()),
                pa.field("chunk_index", pa.int32()),
                pa.field("added_by", pa.string()),
                pa.field("filed_at", pa.string()),
            ]
        )
        raw_table = db.create_table("mempalace_drawers", schema=old_schema)
        raw_table.add(
            [
                {
                    "id": "pre_migration_drawer",
                    "text": "some old content",
                    "vector": [0.0] * 384,
                    "wing": "test_wing",
                    "room": "general",
                    "source_file": "/old/file.py",
                    "chunk_index": 0,
                    "added_by": "miner",
                    "filed_at": "2025-01-01T00:00:00",
                }
            ]
        )

        # Open with the new LanceStore — migration should trigger
        store = open_store(palace_path, create=False)

        # Verify columns were added
        schema_names = set(store._table.schema.names)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore._table internal state for white-box verification
        assert "source_hash" in schema_names
        assert "extractor_version" in schema_names
        assert "chunker_strategy" in schema_names

    def test_migration_existing_rows_get_empty_defaults(self, palace_path):
        """AC-5: Existing drawers have empty-string defaults after migration."""
        import lancedb
        import pyarrow as pa

        db = lancedb.connect(os.path.join(palace_path, "lance"))
        old_schema = pa.schema(
            [
                pa.field("id", pa.string()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), 384)),
                pa.field("wing", pa.string()),
                pa.field("room", pa.string()),
                pa.field("source_file", pa.string()),
                pa.field("chunk_index", pa.int32()),
                pa.field("added_by", pa.string()),
                pa.field("filed_at", pa.string()),
            ]
        )
        raw_table = db.create_table("mempalace_drawers", schema=old_schema)
        raw_table.add(
            [
                {
                    "id": "pre_migration_drawer",
                    "text": "some old content",
                    "vector": [0.0] * 384,
                    "wing": "test_wing",
                    "room": "general",
                    "source_file": "/old/file.py",
                    "chunk_index": 0,
                    "added_by": "miner",
                    "filed_at": "2025-01-01T00:00:00",
                }
            ]
        )

        store = open_store(palace_path, create=False)
        result = store.get(include=["metadatas"], limit=10)

        assert len(result["metadatas"]) == 1
        m = result["metadatas"][0]
        # All string columns added by migration must be "" not None
        OLD_9_COLS = {
            "id",
            "text",
            "vector",
            "wing",
            "room",
            "source_file",
            "chunk_index",
            "added_by",
            "filed_at",
        }
        new_string_cols = [
            name
            for name, type_tag, _ in _META_FIELD_SPEC
            if type_tag == "string" and name not in OLD_9_COLS
        ]
        assert len(new_string_cols) > 0, (
            "expected at least one new string column from _META_FIELD_SPEC"
        )
        for col in new_string_cols:
            assert m[col] == "", f"expected '' for {col!r}, got {m[col]!r}"

    def test_new_palace_has_provenance_columns(self, palace_path):
        """AC-8: A freshly created palace includes all three provenance columns."""
        store = open_store(palace_path, create=True)
        schema_names = set(store._table.schema.names)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore._table internal state for white-box verification
        assert "source_hash" in schema_names
        assert "extractor_version" in schema_names
        assert "chunker_strategy" in schema_names

    def test_multiple_writes_after_migration(self, palace_path):
        """AC-1: Four consecutive add() calls succeed after migrating a 9-column palace."""
        import lancedb
        import pyarrow as pa

        db = lancedb.connect(os.path.join(palace_path, "lance"))
        old_schema = pa.schema(
            [
                pa.field("id", pa.string()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), 384)),
                pa.field("wing", pa.string()),
                pa.field("room", pa.string()),
                pa.field("source_file", pa.string()),
                pa.field("chunk_index", pa.int32()),
                pa.field("added_by", pa.string()),
                pa.field("filed_at", pa.string()),
            ]
        )
        db.create_table("mempalace_drawers", schema=old_schema)

        store = open_store(palace_path, create=False)
        for i in range(4):
            store.add(
                ids=[f"drawer_{i}"],
                documents=[f"distinct content for migration regression test drawer number {i}"],
                metadatas=[{"wing": "test", "room": "general"}],
            )

        assert store.count() == 4

    def test_migration_covers_all_missing_columns(self, palace_path):
        """AC-2: Opening a 9-column palace migrates all columns from _target_drawer_schema."""
        import lancedb
        import pyarrow as pa

        db = lancedb.connect(os.path.join(palace_path, "lance"))
        old_schema = pa.schema(
            [
                pa.field("id", pa.string()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), 384)),
                pa.field("wing", pa.string()),
                pa.field("room", pa.string()),
                pa.field("source_file", pa.string()),
                pa.field("chunk_index", pa.int32()),
                pa.field("added_by", pa.string()),
                pa.field("filed_at", pa.string()),
            ]
        )
        db.create_table("mempalace_drawers", schema=old_schema)

        store = open_store(palace_path, create=False)

        target_names = set(_target_drawer_schema(384).names)
        schema_names = set(store._table.schema.names)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore._table internal state for white-box verification
        assert target_names <= schema_names

    def test_new_palace_has_all_target_columns(self, palace_path):
        """AC-4: A freshly created palace includes all columns from _target_drawer_schema."""
        store = open_store(palace_path, create=True)
        target_names = set(_target_drawer_schema(384).names)
        schema_names = set(store._table.schema.names)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore._table internal state for white-box verification
        assert target_names <= schema_names

    def test_migration_logs_added_columns(self, palace_path, caplog):
        """AC-7: Migration logs the list of added columns at INFO level."""
        import lancedb
        import pyarrow as pa

        db = lancedb.connect(os.path.join(palace_path, "lance"))
        old_schema = pa.schema(
            [
                pa.field("id", pa.string()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), 384)),
                pa.field("wing", pa.string()),
                pa.field("room", pa.string()),
                pa.field("source_file", pa.string()),
                pa.field("chunk_index", pa.int32()),
                pa.field("added_by", pa.string()),
                pa.field("filed_at", pa.string()),
            ]
        )
        db.create_table("mempalace_drawers", schema=old_schema)

        with caplog.at_level(logging.INFO, logger="mempalace"):
            open_store(palace_path, create=False)

        migrating = [
            r.getMessage()
            for r in caplog.records
            if r.levelno == logging.INFO and "Migrating palace schema" in r.getMessage()
        ]
        assert len(migrating) == 1
        assert "hall" in migrating[0]
        assert "language" in migrating[0]
        assert "source_hash" in migrating[0]

    def test_write_with_all_metadata_after_migration(self, palace_path):
        """AC-1/AC-2/AC-3: All _META_FIELD_SPEC fields roundtrip after migrating a 9-column palace."""
        import lancedb
        import pyarrow as pa

        db = lancedb.connect(os.path.join(palace_path, "lance"))
        old_schema = pa.schema(
            [
                pa.field("id", pa.string()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), 384)),
                pa.field("wing", pa.string()),
                pa.field("room", pa.string()),
                pa.field("source_file", pa.string()),
                pa.field("chunk_index", pa.int32()),
                pa.field("added_by", pa.string()),
                pa.field("filed_at", pa.string()),
            ]
        )
        db.create_table("mempalace_drawers", schema=old_schema)

        store = open_store(palace_path, create=False)

        # Build sentinel values programmatically from _META_FIELD_SPEC so that
        # any future field additions are automatically covered.
        sentinel_meta: dict = {}
        for name, type_tag, _ in _META_FIELD_SPEC:
            if type_tag == "string":
                sentinel_meta[name] = f"sentinel_{name}"
            elif type_tag == "int32":
                sentinel_meta[name] = 42
            elif type_tag == "float32":
                sentinel_meta[name] = 0.75

        drawer_id = "sentinel_drawer"
        store.add(
            ids=[drawer_id],
            documents=["roundtrip content for all-metadata migration test"],
            metadatas=[sentinel_meta],
        )

        result = store.get(ids=[drawer_id], include=["metadatas"])
        assert len(result["metadatas"]) == 1
        m = result["metadatas"][0]

        for name, type_tag, _ in _META_FIELD_SPEC:
            assert name in m, f"field {name!r} missing from get() result"
            if type_tag == "string":
                expected = f"sentinel_{name}"
                assert m[name] == expected, f"{name}: expected {expected!r}, got {m[name]!r}"
            elif type_tag == "int32":
                assert m[name] == 42, f"{name}: expected 42, got {m[name]!r}"
            elif type_tag == "float32":
                assert abs(m[name] - 0.75) < 0.01, f"{name}: expected ~0.75, got {m[name]!r}"

    def test_write_with_all_metadata_after_partial_migration(self, palace_path, caplog):
        """AC-1/AC-2/AC-3: Partial-migration roundtrip — 12-column intermediate palace."""
        import lancedb
        import pyarrow as pa

        # 9 original columns + hall, language, symbol_name (intermediate release)
        db = lancedb.connect(os.path.join(palace_path, "lance"))
        partial_schema = pa.schema(
            [
                pa.field("id", pa.string()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), 384)),
                pa.field("wing", pa.string()),
                pa.field("room", pa.string()),
                pa.field("source_file", pa.string()),
                pa.field("chunk_index", pa.int32()),
                pa.field("added_by", pa.string()),
                pa.field("filed_at", pa.string()),
                pa.field("hall", pa.string()),
                pa.field("language", pa.string()),
                pa.field("symbol_name", pa.string()),
            ]
        )
        raw_table = db.create_table("mempalace_drawers", schema=partial_schema)
        raw_table.add(
            [
                {
                    "id": "partial_migration_row",
                    "text": "pre-existing content",
                    "vector": [0.0] * 384,
                    "wing": "test_wing",
                    "room": "general",
                    "source_file": "/old/partial.py",
                    "chunk_index": 0,
                    "added_by": "miner",
                    "filed_at": "2025-06-01T00:00:00",
                    "hall": "session-42",
                    "language": "python",
                    "symbol_name": "MyClass",
                }
            ]
        )

        PARTIAL_12_COLS = {
            "id",
            "text",
            "vector",
            "wing",
            "room",
            "source_file",
            "chunk_index",
            "added_by",
            "filed_at",
            "hall",
            "language",
            "symbol_name",
        }

        # AC-2: migration log lists absent columns only — not the 3 already-present intermediate ones
        with caplog.at_level(logging.INFO, logger="mempalace"):
            store = open_store(palace_path, create=False)

        migrating = [
            r.getMessage()
            for r in caplog.records
            if r.levelno == logging.INFO and "Migrating palace schema" in r.getMessage()
        ]
        assert len(migrating) == 1, f"expected exactly one migration log, got: {migrating}"
        log_msg = migrating[0]
        # Match the Python list-repr form ("'col'") rather than a bare substring,
        # so future column names that happen to contain "hall"/"language"/etc.
        # cannot mask a regression by accident.
        for already_present in ("hall", "language", "symbol_name"):
            assert f"'{already_present}'" not in log_msg, (
                f"{already_present!r} already present in 12-col schema; must not be re-added — "
                f"got: {log_msg!r}"
            )
        absent_cols = [name for name, _, _ in _META_FIELD_SPEC if name not in PARTIAL_12_COLS]
        for col in absent_cols:
            assert f"'{col}'" in log_msg, (
                f"expected newly-added column {col!r} in migration log, got: {log_msg!r}"
            )

        # AC-3: pre-existing row keeps intermediate column values; absent columns use defaults
        existing = store.get(ids=["partial_migration_row"], include=["metadatas"])
        assert len(existing["metadatas"]) == 1
        pre = existing["metadatas"][0]
        assert pre["hall"] == "session-42", f"hall must survive migration, got {pre['hall']!r}"
        assert pre["language"] == "python", (
            f"language must survive migration, got {pre['language']!r}"
        )
        assert pre["symbol_name"] == "MyClass", (
            f"symbol_name must survive migration, got {pre['symbol_name']!r}"
        )
        for name, type_tag, default in _META_FIELD_SPEC:
            if name not in PARTIAL_12_COLS:
                assert pre[name] == default, (
                    f"absent column {name!r}: expected default {default!r}, got {pre[name]!r}"
                )

        # AC-1: full metadata roundtrip for a drawer written after partial migration
        sentinel_meta: dict = {}
        for name, type_tag, _ in _META_FIELD_SPEC:
            if type_tag == "string":
                sentinel_meta[name] = f"sentinel_{name}"
            elif type_tag == "int32":
                sentinel_meta[name] = 42
            elif type_tag == "float32":
                sentinel_meta[name] = 0.75

        store.add(
            ids=["partial_sentinel_drawer"],
            documents=["roundtrip content for partial-migration metadata test"],
            metadatas=[sentinel_meta],
        )

        result = store.get(ids=["partial_sentinel_drawer"], include=["metadatas"])
        assert len(result["metadatas"]) == 1
        m = result["metadatas"][0]
        for name, type_tag, _ in _META_FIELD_SPEC:
            assert name in m, f"field {name!r} missing from get() result"
            if type_tag == "string":
                expected = f"sentinel_{name}"
                assert m[name] == expected, f"{name}: expected {expected!r}, got {m[name]!r}"
            elif type_tag == "int32":
                assert m[name] == 42, f"{name}: expected 42, got {m[name]!r}"
            elif type_tag == "float32":
                assert abs(m[name] - 0.75) < 0.01, f"{name}: expected ~0.75, got {m[name]!r}"


class TestDeleteBySourceFile:
    def test_deletes_drawers_for_source_file(self, palace_path):
        """delete_by_source_file() removes all drawers for the given file in the wing."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["d1", "d2", "d3"],
            documents=["chunk one", "chunk two", "other file"],
            metadatas=[
                {"wing": "w", "room": "r", "source_file": "/project/a.py"},
                {"wing": "w", "room": "r", "source_file": "/project/a.py"},
                {"wing": "w", "room": "r", "source_file": "/project/b.py"},
            ],
        )
        deleted = store.delete_by_source_file("/project/a.py", "w")
        assert deleted == 2
        assert store.count() == 1

    def test_returns_zero_when_not_found(self, palace_path):
        store = open_store(palace_path, create=True)
        deleted = store.delete_by_source_file("/nonexistent.py", "w")
        assert deleted == 0

    def test_wing_scoped(self, palace_path):
        """delete_by_source_file() only removes drawers in the specified wing."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["w1", "w2"],
            documents=["content in wing alpha", "content in wing beta"],
            metadatas=[
                {"wing": "alpha", "room": "r", "source_file": "/shared/file.py"},
                {"wing": "beta", "room": "r", "source_file": "/shared/file.py"},
            ],
        )
        deleted = store.delete_by_source_file("/shared/file.py", "alpha")
        assert deleted == 1
        assert store.count() == 1
        remaining = store.get(include=["metadatas"])
        assert remaining["metadatas"][0]["wing"] == "beta"

    def test_special_quote_in_path(self, palace_path):
        """Paths with single quotes are handled safely (SQL-escaped)."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["sq1"],
            documents=["content here"],
            metadatas=[{"wing": "w", "room": "r", "source_file": "/it's/here.py"}],
        )
        deleted = store.delete_by_source_file("/it's/here.py", "w")
        assert deleted == 1
        assert store.count() == 0


class TestDeleteBySourceFiles:
    def test_deletes_multiple_source_files_with_one_lance_delete(self, palace_path):
        """AC-2: multiple source files removed by one IN-predicate delete; count matches; non-target rows remain."""
        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)
        store.add(
            ids=["f1c0", "f1c1", "f2c0", "other"],
            documents=[
                "file1 chunk0 content",
                "file1 chunk1 content",
                "file2 chunk0 content",
                "other file content",
            ],
            metadatas=[
                {"wing": "w", "room": "r", "source_file": "/src/file1.py"},
                {"wing": "w", "room": "r", "source_file": "/src/file1.py"},
                {"wing": "w", "room": "r", "source_file": "/src/file2.py"},
                {"wing": "w", "room": "r", "source_file": "/src/other.py"},
            ],
        )

        delete_calls = []
        table = store._table
        assert table is not None
        original_delete = table.delete

        def _spy(condition: str):
            delete_calls.append(condition)
            return original_delete(condition)

        table.delete = _spy  # type: ignore[method-assign]  # reason: spy on Lance table delete for batch-count assertion

        deleted = store.delete_by_source_files(["/src/file1.py", "/src/file2.py"], "w")

        assert deleted == 3
        assert store.count() == 1
        assert len(delete_calls) == 1, (
            f"expected 1 delete call for one IN-predicate batch, got {len(delete_calls)}: {delete_calls}"
        )
        remaining = store.get(include=["metadatas"])
        assert remaining["metadatas"][0]["source_file"] == "/src/other.py"

    def test_empty_or_nonmatching_source_files_do_not_delete(self, palace_path):
        """AC-3: empty input and non-matching files return 0 without calling table.delete."""
        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)
        store.add(
            ids=["keep1"],
            documents=["content that must not be deleted"],
            metadatas=[{"wing": "w", "room": "r", "source_file": "/src/keep.py"}],
        )

        delete_calls = []
        table = store._table
        assert table is not None
        original_delete = table.delete

        def _spy(condition: str):
            delete_calls.append(condition)
            return original_delete(condition)

        table.delete = _spy  # type: ignore[method-assign]  # reason: spy on Lance table delete for no-delete assertion

        deleted_empty = store.delete_by_source_files([], "w")
        assert deleted_empty == 0
        assert len(delete_calls) == 0, "empty input must not call table.delete"

        deleted_nomatch = store.delete_by_source_files(["/src/nonexistent.py"], "w")
        assert deleted_nomatch == 0
        assert len(delete_calls) == 0, "no-match input must not call table.delete (count is 0)"

        assert store.count() == 1

    def test_bulk_delete_escapes_quotes_and_stays_wing_scoped(self, palace_path):
        """AC-4: single quotes in source_file and wing are escaped; only target wing rows deleted."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["alpha_quoted", "beta_quoted", "alpha_other"],
            documents=[
                "file with quotes in alpha wing content",
                "file with quotes in beta wing content",
                "other alpha file content",
            ],
            metadatas=[
                {"wing": "alpha", "room": "r", "source_file": "/it's/path.py"},
                {"wing": "beta", "room": "r", "source_file": "/it's/path.py"},
                {"wing": "alpha", "room": "r", "source_file": "/other.py"},
            ],
        )

        # Delete the quoted path only in alpha; beta row must survive
        deleted = store.delete_by_source_files(["/it's/path.py"], "alpha")
        assert deleted == 1
        assert store.count() == 2

        remaining = store.get(include=["metadatas"])
        wings = {m["wing"] for m in remaining["metadatas"]}
        assert "beta" in wings, "beta wing row must not be deleted"
        assert "alpha" in wings, "other alpha file must not be deleted"

    def test_large_stale_set_deletes_in_bounded_batches(self, palace_path, monkeypatch):
        """AC-6: a stale set spanning multiple batches removes all rows and produces a bounded Lance version count."""
        import math

        import mempalace_code.storage as storage_mod

        small_batch = 3
        monkeypatch.setattr(storage_mod, "BULK_DELETE_BATCH_SIZE", small_batch)

        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)
        n_files = 12  # spans ceil(12/3) = 4 batches
        ids, docs, metas = [], [], []
        for i in range(n_files):
            ids.append(f"bulk{i}")
            docs.append(f"bulk delete file {i} chunk content for test")
            metas.append({"wing": "bw", "room": "general", "source_file": f"/src/file{i}.py"})

        store.add(ids=ids, documents=docs, metadatas=metas)
        table = store._table
        assert table is not None
        versions_before = len(table.list_versions())

        source_files = [f"/src/file{i}.py" for i in range(n_files)]
        deleted = store.delete_by_source_files(source_files, "bw")

        assert deleted == n_files
        assert store.count() == 0

        versions_after = len(table.list_versions())
        max_expected = versions_before + math.ceil(n_files / small_batch)
        assert versions_after <= max_expected, (
            f"bounded batches: expected at most {max_expected} versions "
            f"(before={versions_before} + ceil({n_files}/{small_batch})={math.ceil(n_files / small_batch)}), "
            f"got {versions_after}"
        )


class TestStaleSweepProvenance:
    def test_base_scoped_methods_fail_closed_and_unscoped_methods_remain_compatible(self):
        class _Fallback:
            def delete_by_source_file(self, source_file, wing):
                return int(source_file == "owned.py" and wing == "w")

        fallback = cast("DrawerStore", _Fallback())
        assert DrawerStore.get_source_file_hashes(fallback, "w") == {}
        assert DrawerStore.get_source_file_hashes(fallback, "w", project_root="/project") is None
        assert DrawerStore.delete_by_source_files(fallback, ["owned.py"], "w") == 1
        assert (
            DrawerStore.delete_by_source_files(fallback, ["owned.py"], "w", project_root="/project")
            == 0
        )

    def test_guarded_inventory_and_delete_preserve_mixed_provenance(self, palace_path, tmp_path):
        project = (tmp_path / "project").resolve()
        other = (tmp_path / "other").resolve()
        project.mkdir()
        other.mkdir()
        owned = str(project / "owned.py")
        mixed = str(project / "mixed.py")
        legacy = str(project / "legacy.py")
        diary = str(project / "diary.py")
        external = str(other / "external.py")
        invalid_hash = str(project / "invalid-hash.py")
        nested_root = project / "nested"
        nested_root.mkdir()
        (nested_root / ".git").mkdir()
        nested = str(nested_root / "nested.py")

        store = open_store(palace_path, create=True)
        store.add(
            ids=[
                "owned",
                "mixed-file",
                "mixed-manual",
                "legacy",
                "diary",
                "external",
                "invalid-hash",
                "nested",
            ],
            documents=[f"content for {name}" for name in range(8)],
            metadatas=[
                {
                    "wing": "w",
                    "room": "r",
                    "source_file": owned,
                    "source_hash": "a" * 32,
                    "ingest_mode": "file",
                },
                {
                    "wing": "w",
                    "room": "r",
                    "source_file": mixed,
                    "source_hash": "b" * 32,
                    "ingest_mode": "file",
                },
                {"wing": "protected-wing", "room": "r", "source_file": mixed},
                {
                    "wing": "w",
                    "room": "r",
                    "source_file": legacy,
                    "source_hash": "c" * 32,
                },
                {
                    "wing": "w",
                    "room": "diary",
                    "source_file": diary,
                    "source_hash": "d" * 32,
                    "ingest_mode": "file",
                    "type": "diary_entry",
                },
                {
                    "wing": "w",
                    "room": "r",
                    "source_file": external,
                    "source_hash": "e" * 32,
                    "ingest_mode": "file",
                },
                {
                    "wing": "w",
                    "room": "r",
                    "source_file": invalid_hash,
                    "source_hash": "A" * 32,
                    "ingest_mode": "file",
                },
                {
                    "wing": "w",
                    "room": "r",
                    "source_file": nested,
                    "source_hash": "f" * 32,
                    "ingest_mode": "file",
                },
            ],
        )

        protected: set[str] = set()
        inventory = store.get_source_file_hashes(
            "w", project_root=project, protected_source_files=protected
        )
        assert inventory == {owned: "a" * 32, mixed: "b" * 32}
        assert protected == {mixed, legacy, diary, invalid_hash}

        deleted = store.delete_by_source_files(
            [owned, mixed, legacy, diary, external, invalid_hash, nested, "relative.py"],
            "w",
            project_root=project,
        )
        assert deleted == 2
        remaining = store.get(include=["documents", "metadatas"], limit=100)
        survivors = dict(zip(remaining["ids"], remaining["documents"]))
        assert survivors == {
            "mixed-manual": "content for 2",
            "legacy": "content for 3",
            "diary": "content for 4",
            "external": "content for 5",
            "invalid-hash": "content for 6",
            "nested": "content for 7",
        }

    def test_guarded_inventory_fails_closed_for_missing_metadata_and_invalid_scope(self, tmp_path):
        project = (tmp_path / "project").resolve()
        project.mkdir()
        table = _ProjectedTable(
            [
                {
                    "source_file": str(project / "file.py"),
                    "source_hash": "hash",
                    "wing": "w",
                    "ingest_mode": "file",
                    "type": "",
                }
            ],
            fail_on_columns={"ingest_mode"},
        )
        store = _store_with_projected_table(table)
        protected: set[str] = set()

        assert (
            store.get_source_file_hashes(
                "w", project_root=project, protected_source_files=protected
            )
            is None
        )
        assert protected == set()
        assert store.get_source_file_hashes("w", project_root="relative/project") is None
        assert store.get_source_file_hashes("w", project_root=tmp_path / "missing-project") is None

        successful_empty = _store_with_projected_table(
            _ProjectedTable(
                [
                    {
                        "source_file": str(project / "other.py"),
                        "source_hash": "a" * 32,
                        "wing": "other",
                        "ingest_mode": "file",
                        "type": "",
                    }
                ]
            )
        )
        assert successful_empty.get_source_file_hashes("w", project_root=project) == {}

    def test_guarded_inventory_rejects_noncanonical_and_malformed_sources(self, tmp_path):
        project = (tmp_path / "project").resolve()
        project.mkdir()
        rows = [
            {
                "source_file": source,
                "source_hash": "hash",
                "wing": "w",
                "ingest_mode": "file",
                "type": "",
            }
            for source in (
                str(project / ".." / "project" / "alias.py"),
                str(tmp_path / "project-sibling" / "file.py"),
                "relative.py",
                "",
                None,
            )
        ]
        table = _ProjectedTable(rows)
        store = _store_with_projected_table(table)

        assert store.get_source_file_hashes("w", project_root=project) == {}

    def test_guarded_inventory_rejects_invalid_hash_shapes_and_protects_sources(self, tmp_path):
        project = (tmp_path / "project").resolve()
        project.mkdir()
        rows = [
            {
                "source_file": str(project / f"{index}.py"),
                "source_hash": source_hash,
                "wing": "w",
                "ingest_mode": "file",
                "type": "",
            }
            for index, source_hash in enumerate([None, "", "A" * 32, "a" * 31, "g" * 32])
        ]
        table = _ProjectedTable(rows)
        store = _store_with_projected_table(table)
        protected: set[str] = set()

        assert (
            store.get_source_file_hashes(
                "w", project_root=project, protected_source_files=protected
            )
            == {}
        )
        assert protected == {row["source_file"] for row in rows}

    @pytest.mark.parametrize("git_shape", ["directory", "file"])
    def test_guarded_inventory_rejects_nested_repository_boundaries(self, tmp_path, git_shape):
        project = (tmp_path / "project").resolve()
        nested = project / "nested"
        nested.mkdir(parents=True)
        marker = nested / ".git"
        if git_shape == "directory":
            marker.mkdir()
        else:
            marker.write_text("gitdir: elsewhere", encoding="utf-8")
        source = str(nested / "deleted.py")
        table = _ProjectedTable(
            [
                {
                    "source_file": source,
                    "source_hash": "f" * 32,
                    "wing": "w",
                    "ingest_mode": "file",
                    "type": "",
                }
            ]
        )
        store = _store_with_projected_table(table)

        assert store.get_source_file_hashes("w", project_root=project) == {}

    def test_guarded_inventory_owns_sources_under_a_deleted_directory(self, tmp_path):
        """A deleted or renamed directory must not hide its files from the stale sweep."""
        project = (tmp_path / "project").resolve()
        project.mkdir()
        source = str(project / "removed-directory" / "deleted.py")
        table = _ProjectedTable(
            [
                {
                    "source_file": source,
                    "source_hash": "f" * 32,
                    "wing": "w",
                    "ingest_mode": "file",
                    "type": "",
                }
            ]
        )
        store = _store_with_projected_table(table)

        assert store.get_source_file_hashes("w", project_root=project) == {source: "f" * 32}

    def test_guarded_inventory_still_rejects_existing_nested_git_below_missing_dir(self, tmp_path):
        project = (tmp_path / "project").resolve()
        (project / "vendored" / ".git").mkdir(parents=True)
        source = str(project / "vendored" / "gone" / "deleted.py")
        table = _ProjectedTable(
            [
                {
                    "source_file": source,
                    "source_hash": "f" * 32,
                    "wing": "w",
                    "ingest_mode": "file",
                    "type": "",
                }
            ]
        )
        store = _store_with_projected_table(table)

        assert store.get_source_file_hashes("w", project_root=project) == {}


class TestGetSourceFileHashes:
    def test_empty_table_returns_empty_dict(self, palace_path):
        store = open_store(palace_path, create=True)
        result = store.get_source_file_hashes("any_wing")
        assert result == {}

    def test_returns_hashes_for_wing(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["h1", "h2", "h3"],
            documents=["content a", "content b", "content c"],
            metadatas=[
                {"wing": "proj", "room": "r", "source_file": "/a.py", "source_hash": "abc123"},
                {"wing": "proj", "room": "r", "source_file": "/b.py", "source_hash": "def456"},
                {"wing": "other", "room": "r", "source_file": "/c.py", "source_hash": "ghi789"},
            ],
        )
        result = store.get_source_file_hashes("proj")
        assert result == {"/a.py": "abc123", "/b.py": "def456"}

    def test_wing_filter_excludes_other_wings(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["x1"],
            documents=["some other wing content"],
            metadatas=[
                {"wing": "other", "room": "r", "source_file": "/x.py", "source_hash": "aaa"}
            ],
        )
        result = store.get_source_file_hashes("target_wing")
        assert result == {}

    def test_deduplicates_by_first_hash(self, palace_path):
        """Multiple chunks per file share the same hash; only one entry is returned."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["c1", "c2"],
            documents=["chunk one content text", "chunk two content text"],
            metadatas=[
                {"wing": "w", "room": "r", "source_file": "/f.py", "source_hash": "samehash"},
                {"wing": "w", "room": "r", "source_file": "/f.py", "source_hash": "samehash"},
            ],
        )
        result = store.get_source_file_hashes("w")
        assert result == {"/f.py": "samehash"}


# =============================================================================
# _META_FIELD_SPEC consistency and metadata roundtrip tests (AC-4, AC-6)
# =============================================================================


class TestSafeOptimize:
    def _add_optimize_fixture(self, store, doc_id):
        store.add(
            ids=[doc_id],
            documents=[f"safe optimize retention test document {doc_id}"],
            metadatas=[{"wing": "w", "room": "r"}],
        )

    def _pre_optimize_archives(self, palace_path):
        return sorted(os.listdir(managed_backups_dir(palace_path)))

    def test_happy_path_returns_true_and_readable(self, palace_path):
        """AC-1: safe_optimize(backup_first=False) returns True; row count unchanged; table readable."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["so1", "so2"],
            documents=["safe optimize test document one", "safe optimize test document two"],
            metadatas=[
                {"wing": "w", "room": "r"},
                {"wing": "w", "room": "r"},
            ],
        )
        pre_count = store.count()

        result = store.safe_optimize(palace_path, backup_first=False)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert result is True
        assert store.count() == pre_count
        rows = store.get(limit=1)
        assert len(rows["ids"]) == 1

    def test_successful_optimize_runs_post_cleanup(self, palace_path):
        """safe_optimize prunes verified stale Lance versions after a successful optimize."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["cleanup_after_optimize"],
            documents=["post optimize cleanup test content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )

        cleanup = store.cleanup_stale_fragments  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type
        with patch.object(store, "cleanup_stale_fragments", wraps=cleanup) as mock_cleanup:
            result = store.safe_optimize(palace_path, backup_first=False)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert result is True
        mock_cleanup.assert_called_once_with(older_than_days=0, unsafe_now=False)

    def test_post_cleanup_failure_does_not_fail_successful_optimize(self, palace_path, caplog):
        """Post-optimize cleanup is best-effort; backup/optimize success remains success."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["cleanup_after_optimize_failure"],
            documents=["post optimize cleanup failure test content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )

        with patch.object(
            store,
            "cleanup_stale_fragments",
            return_value={"ok": False, "error": "cleanup unavailable"},
        ):
            with caplog.at_level(logging.WARNING):
                result = store.safe_optimize(palace_path, backup_first=False)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert result is True
        assert "Post-optimize stale-version cleanup did not complete" in caplog.text

    def test_backup_first_creates_backup_file(self, palace_path, tmp_dir):
        """AC-2: safe_optimize(backup_first=True) creates a pre_optimize_*.tar.gz under backups/."""
        import glob

        store = open_store(palace_path, create=True)
        store.add(
            ids=["bk1"],
            documents=["backup before optimize test content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )

        result = store.safe_optimize(palace_path, backup_first=True)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert result is True
        backup_dir = managed_backups_dir(palace_path)
        assert os.path.isdir(backup_dir), f"backups/ dir not created at {backup_dir}"
        archives = glob.glob(os.path.join(backup_dir, "pre_optimize_*.tar.gz"))
        assert len(archives) == 1, f"Expected 1 backup archive, found: {archives}"

    def test_backup_failure_returns_false_and_skips_optimize(self, palace_path):
        """AC-3: When create_backup raises, safe_optimize returns False and _table.optimize() is NOT called."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["fail1"],
            documents=["backup failure test content here"],
            metadatas=[{"wing": "w", "room": "r"}],
        )

        with patch(
            "mempalace_code.backup.create_backup", side_effect=OSError("disk full")
        ) as mock_backup:
            with patch.object(store._table, "optimize") as mock_optimize:  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore._table internal state for white-box verification
                result = store.safe_optimize(palace_path, backup_first=True)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert result is False
        mock_backup.assert_called_once()
        mock_optimize.assert_not_called()

    def test_retention_prunes_old_pre_optimize_archives(self, palace_path, tmp_dir, monkeypatch):
        """AC-1: keep only the newest N pre-optimize archives after successful optimize."""
        store = open_store(palace_path, create=True)
        self._add_optimize_fixture(store, "retain1")

        monkeypatch.setenv("MEMPALACE_BACKUP_RETAIN_COUNT", "2")
        fake_datetime = MagicMock()
        fake_datetime.now.side_effect = [
            datetime(2026, 1, 1, 12, 0, 0),
            datetime(2026, 1, 1, 12, 0, 0),  # metadata timestamp
            datetime(2026, 1, 1, 12, 0, 1),
            datetime(2026, 1, 1, 12, 0, 1),  # metadata timestamp
            datetime(2026, 1, 1, 12, 0, 2),
            datetime(2026, 1, 1, 12, 0, 2),  # metadata timestamp
        ]

        with patch("mempalace_code.backup.datetime", fake_datetime):
            results = [store.safe_optimize(palace_path, backup_first=True) for _ in range(3)]  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert results == [True, True, True]
        archives = self._pre_optimize_archives(palace_path)
        assert archives == [
            "pre_optimize_20260101_120001_000000.tar.gz",
            "pre_optimize_20260101_120002_000000.tar.gz",
        ]

    def test_default_pre_optimize_retention_prunes_to_bound(
        self, palace_path, tmp_dir, monkeypatch
    ):
        """Six default safe_optimize cycles retain the two newest recovery points."""
        monkeypatch.delenv("MEMPALACE_BACKUP_RETAIN_COUNT", raising=False)

        store = open_store(palace_path, create=True)
        self._add_optimize_fixture(store, "retain_default_bound")

        # Two datetime.now() calls per cycle (filename + metadata), six cycles = 12 calls.
        fake_datetime = MagicMock()
        fake_datetime.now.side_effect = [
            datetime(2026, 1, 1, 12, 1, 0),
            datetime(2026, 1, 1, 12, 1, 0),
            datetime(2026, 1, 1, 12, 1, 1),
            datetime(2026, 1, 1, 12, 1, 1),
            datetime(2026, 1, 1, 12, 1, 2),
            datetime(2026, 1, 1, 12, 1, 2),
            datetime(2026, 1, 1, 12, 1, 3),
            datetime(2026, 1, 1, 12, 1, 3),
            datetime(2026, 1, 1, 12, 1, 4),
            datetime(2026, 1, 1, 12, 1, 4),
            datetime(2026, 1, 1, 12, 1, 5),
            datetime(2026, 1, 1, 12, 1, 5),
        ]

        with patch("mempalace_code.backup.datetime", fake_datetime):
            results = [store.safe_optimize(palace_path, backup_first=True) for _ in range(6)]  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert results == [True] * 6
        archives = self._pre_optimize_archives(palace_path)
        # The shared automatic pool retains only the two newest recovery points.
        assert archives == [
            "pre_optimize_20260101_120104_000000.tar.gz",
            "pre_optimize_20260101_120105_000000.tar.gz",
        ]

    def test_explicit_zero_retention_keeps_all_pre_optimize_archives(
        self, palace_path, tmp_dir, monkeypatch
    ):
        """AC-3: explicit backup_retain_count=0 (keep-all) leaves all pre_optimize archives intact."""
        monkeypatch.setenv("MEMPALACE_BACKUP_RETAIN_COUNT", "0")

        store = open_store(palace_path, create=True)
        self._add_optimize_fixture(store, "retain_explicit_zero")

        fake_datetime = MagicMock()
        fake_datetime.now.side_effect = [
            datetime(2026, 1, 1, 12, 2, 0),
            datetime(2026, 1, 1, 12, 2, 0),
            datetime(2026, 1, 1, 12, 2, 1),
            datetime(2026, 1, 1, 12, 2, 1),
            datetime(2026, 1, 1, 12, 2, 2),
            datetime(2026, 1, 1, 12, 2, 2),
            datetime(2026, 1, 1, 12, 2, 3),
            datetime(2026, 1, 1, 12, 2, 3),
            datetime(2026, 1, 1, 12, 2, 4),
            datetime(2026, 1, 1, 12, 2, 4),
            datetime(2026, 1, 1, 12, 2, 5),
            datetime(2026, 1, 1, 12, 2, 5),
        ]

        with patch("mempalace_code.backup.datetime", fake_datetime):
            results = [store.safe_optimize(palace_path, backup_first=True) for _ in range(6)]  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert results == [True] * 6
        archives = self._pre_optimize_archives(palace_path)
        assert len(archives) == 6

    def test_retention_preserves_non_pre_optimize_files(self, palace_path, tmp_dir, monkeypatch):
        """Automatic-looking names without origin evidence remain protected."""
        store = open_store(palace_path, create=True)
        self._add_optimize_fixture(store, "retain_scope")
        backup_dir = managed_backups_dir(palace_path)
        os.makedirs(backup_dir)
        for name in (
            "pre_optimize_20260101_115900.tar.gz",
            "mempalace_backup_20260101_115900.tar.gz",
            "scheduled_20260101_115900.tar.gz",
            "notes.txt",
        ):
            with open(os.path.join(backup_dir, name), "w") as f:
                f.write("sentinel")

        monkeypatch.setenv("MEMPALACE_BACKUP_RETAIN_COUNT", "1")
        fake_datetime = MagicMock()
        fake_datetime.now.return_value = datetime(2026, 1, 1, 12, 2, 0)

        with patch("mempalace_code.backup.datetime", fake_datetime):
            result = store.safe_optimize(palace_path, backup_first=True)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert result is True
        assert sorted(os.listdir(backup_dir)) == [
            "mempalace_backup_20260101_115900.tar.gz",
            "notes.txt",
            "pre_optimize_20260101_115900.tar.gz",
            "pre_optimize_20260101_120200_000000.tar.gz",
            "scheduled_20260101_115900.tar.gz",
        ]

    def test_retention_prune_error_is_warning_not_failure(
        self, palace_path, tmp_dir, monkeypatch, caplog
    ):
        """AC-4: failed pruning logs WARNING and does not mask successful optimize."""
        store = open_store(palace_path, create=True)
        self._add_optimize_fixture(store, "retain_warning")
        backup_dir = managed_backups_dir(palace_path)
        from mempalace_code.backup import create_backup

        monkeypatch.setenv("MEMPALACE_BACKUP_RETAIN_COUNT", "0")
        prior = [create_backup(palace_path, kind="pre_optimize")[1] for _ in range(2)]
        monkeypatch.setenv("MEMPALACE_BACKUP_RETAIN_COUNT", "2")
        real_unlink = os.unlink

        def refuse_expiry(path, *args, **kwargs):
            if path == os.path.basename(prior[0]) and "dir_fd" in kwargs:
                raise PermissionError("injected expiry refusal")
            return real_unlink(path, *args, **kwargs)

        with patch("mempalace_code.backup.os.unlink", side_effect=refuse_expiry):
            with caplog.at_level(logging.WARNING, logger="mempalace"):
                result = store.safe_optimize(palace_path, backup_first=True)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert result is True
        assert all(os.path.isfile(path) for path in prior)
        assert len(os.listdir(backup_dir)) == 3
        warning_msgs = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
        assert any(
            "Backup retention deferred: injected expiry refusal" in msg for msg in warning_msgs
        )

    def test_backup_failure_logs_error(self, palace_path, caplog):
        """AC-3: Backup failure is logged at ERROR level."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["logfail1"],
            documents=["backup failure logging test content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )

        with patch("mempalace_code.backup.create_backup", side_effect=OSError("no space")):
            with caplog.at_level(logging.ERROR, logger="mempalace"):
                store.safe_optimize(palace_path, backup_first=True)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        error_msgs = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
        assert any("backup" in m.lower() for m in error_msgs), f"No error logged: {error_msgs}"

    def test_trailing_slash_does_not_misplace_backup(self, palace_path, tmp_dir):
        """Path normalisation: trailing slash on palace_path must not break backup dir placement."""
        import glob

        store = open_store(palace_path, create=True)
        store.add(
            ids=["slash1"],
            documents=["trailing slash path normalisation test content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )

        result = store.safe_optimize(palace_path + "/", backup_first=True)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert result is True
        backup_dir = managed_backups_dir(palace_path)
        archives = glob.glob(os.path.join(backup_dir, "pre_optimize_*.tar.gz"))
        assert len(archives) == 1, f"backup should be sibling of palace, found: {archives}"

    def test_optimize_exception_returns_false_and_does_not_propagate(self, palace_path):
        """F-1 regression: if _table.optimize() raises, safe_optimize returns False (not exception)."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["exc1"],
            documents=["optimize exception propagation test content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )

        with patch.object(store._table, "optimize", side_effect=RuntimeError("disk full")):  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore._table internal state for white-box verification
            result = store.safe_optimize(palace_path, backup_first=False)  # type: ignore[reportAttributeAccessIssue]  # reason: LanceStore implements SafeOptimizeStore; test verified by fixture setup

        assert result is False

    def test_reopen_failure_after_optimize_returns_false(self, tmp_path):
        """safe_optimize must verify a fresh Lance handle after optimize."""
        table = _OptimizableTable([{"wing": "w", "room": "r"}])
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: fault-injection fake
        store._db = _ReopenDB(error=RuntimeError("missing fragment after reopen"))  # type: ignore[reportAttributeAccessIssue]  # reason: fault-injection fake only needs open_table for this path

        result = store.safe_optimize(str(tmp_path / "palace"), backup_first=False)

        assert result is False
        assert table.optimize_calls
        assert store._db.open_calls == 1  # type: ignore[reportAttributeAccessIssue]  # reason: _db is a _ReopenDB test double; open_calls is a test-only tracking attribute


class TestOptimizeStoreAdapter:
    """Adapter tests for optimize_store() — separate from direct safe_optimize() tests."""

    def test_adapter_lance_happy_path_returns_supported_result(self, palace_path):
        """AC-1 adapter: optimize_store() on a healthy LanceStore returns ok=True, supported=True."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["ad1"],
            documents=["adapter happy path test"],
            metadatas=[{"wing": "w", "room": "r"}],
        )
        pre_count = store.count()

        result = optimize_store(store, palace_path, backup_first=False)

        assert isinstance(result, OptimizeResult)
        assert result.ok is True
        assert result.supported is True
        assert store.count() == pre_count
        rows = store.get(limit=1)
        assert len(rows["ids"]) == 1

    def test_adapter_backup_failure_returns_failed_result_and_skips_optimize(self, palace_path):
        """AC-2 adapter: backup_first=True with create_backup raising OSError returns ok=False, supported=True; table.optimize not called."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["ad2"],
            documents=["adapter backup failure test"],
            metadatas=[{"wing": "w", "room": "r"}],
        )

        with patch("mempalace_code.backup.create_backup", side_effect=OSError("no space")):
            with patch.object(store._table, "optimize") as mock_optimize:  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore._table internal state for white-box verification
                result = optimize_store(store, palace_path, backup_first=True)

        assert isinstance(result, OptimizeResult)
        assert result.ok is False
        assert result.supported is True
        mock_optimize.assert_not_called()


class TestMetaFieldSpec:
    def test_meta_field_spec_consistency(self):
        """AC-4: _META_KEYS, _META_DEFAULTS.keys(), and schema column names are identical sets."""
        schema_meta_names = {
            f.name for f in _target_drawer_schema(384) if f.name not in ("id", "text", "vector")
        }
        assert set(_META_KEYS) == schema_meta_names
        assert set(_META_DEFAULTS.keys()) == schema_meta_names

    def test_meta_field_spec_no_duplicates(self):
        """Every field name in _META_FIELD_SPEC is unique."""
        names = [name for name, _, _ in _META_FIELD_SPEC]
        assert len(names) == len(set(names))

    def test_metadata_roundtrip_all_fields(self, palace_path):
        """AC-6: non-default values for string, int, and float fields survive get/query/iter_all."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["rt1"],
            documents=["roundtrip test document for metadata field coverage"],
            metadatas=[
                {
                    "wing": "test_wing",
                    "room": "test_room",
                    "hall": "test_hall",
                    "date": "2026-01-01",
                    "compression_ratio": 2.5,
                    "original_tokens": 42,
                }
            ],
        )

        # get()
        result = store.get(ids=["rt1"], include=["metadatas"])
        m = result["metadatas"][0]
        assert m["hall"] == "test_hall"
        assert m["date"] == "2026-01-01"
        assert abs(m["compression_ratio"] - 2.5) < 0.01
        assert m["original_tokens"] == 42

        # query()
        q_result = store.query(
            query_texts=["roundtrip test document"],
            n_results=1,
            include=["metadatas"],
        )
        qm = q_result["metadatas"][0][0]
        assert qm["hall"] == "test_hall"
        assert qm["date"] == "2026-01-01"
        assert abs(qm["compression_ratio"] - 2.5) < 0.01
        assert qm["original_tokens"] == 42

        # iter_all()
        batches = list(store.iter_all())
        rows = [row for batch in batches for row in batch]
        assert len(rows) == 1
        row = rows[0]
        assert row["hall"] == "test_hall"
        assert row["date"] == "2026-01-01"
        assert abs(row["compression_ratio"] - 2.5) < 0.01
        assert row["original_tokens"] == 42


# =============================================================================
# Fragment corruption detection and recovery (FIX-LANCE-CORRUPT)
# =============================================================================


def _find_data_files(palace_path: str) -> set:
    """Return the set of .lance fragment files under the LanceDB data directory."""
    import glob

    pattern = os.path.join(palace_path, "lance", "mempalace_drawers.lance", "data", "*.lance")
    return set(glob.glob(pattern))


def _corrupt_newest_fragment(palace_path: str, files_before: set) -> str | None:
    """Rename a fragment file that appeared after files_before. Returns the renamed path or None."""
    files_after = _find_data_files(palace_path)
    new_files = files_after - files_before
    if not new_files:
        return None
    target = sorted(new_files)[0]
    renamed = target + ".corrupt_test"
    os.rename(target, renamed)
    return renamed


class _RecoveryProbeTable(_ProjectedTable):
    def __init__(self, *, transient_count=False, failing_probe=None, healthy_current=False):
        super().__init__(
            [{"wing": "test", "room": "general", "vector": [1.0]}] * 3,
            versions=[{"version": version} for version in (1, 2, 3)],
        )
        self.version = 3
        self.count_calls = {version: 0 for version in (1, 2, 3)}
        self.head_calls = []
        self.scan_versions = []
        self.restored = []
        self.transient_count = transient_count
        self.failing_probe = failing_probe
        self.healthy_current = healthy_current

    def count_rows(self):
        self.count_calls[self.version] += 1
        if self.version == 2:
            if self.failing_probe == "count":
                raise RuntimeError("candidate count probe failed")
            if self.transient_count and self.count_calls[2] == 2:
                raise RuntimeError("transient second candidate count failed")
        return self.version

    def head(self, limit):
        self.head_calls.append(self.version)
        if (self.version == 3 and not self.healthy_current) or (
            self.version == 2 and self.failing_probe == "head"
        ):
            raise RuntimeError("head probe failed")
        return super().head(limit)

    def scanner(self, *, columns):
        self.scan_versions.append(self.version)
        scanner = super().scanner(columns=columns)
        if self.version == 2 and self.failing_probe == "aggregation":
            return _ProjectedScanner(scanner.to_table().drop(["room"]))
        return scanner

    def checkout(self, version):
        super().checkout(version)
        self.version = version

    def checkout_latest(self):
        super().checkout_latest()
        self.version = 3

    def restore(self, version):
        self.restored.append(version)


class TestLanceHealth:
    """AC-1 through AC-4: health_check() and recover_to_last_working_version()."""

    @pytest.mark.parametrize("dry_run", [True, False], ids=["preview", "apply"])
    @pytest.mark.parametrize(
        ("transient_count", "failing_probe", "healthy_current", "candidate"),
        [
            pytest.param(True, None, False, 2, id="transient-second-count"),
            pytest.param(False, None, False, 2, id="healthy-candidate"),
            pytest.param(False, "count", False, 1, id="failed-count-probe"),
            pytest.param(False, "head", False, 1, id="failed-head-probe"),
            pytest.param(False, "aggregation", False, 1, id="failed-aggregation-probe"),
            pytest.param(False, None, True, None, id="healthy-current"),
        ],
    )
    def test_recover_synthetic_candidate_selection(
        self, dry_run, transient_count, failing_probe, healthy_current, candidate
    ):
        table = _RecoveryProbeTable(
            transient_count=transient_count,
            failing_probe=failing_probe,
            healthy_current=healthy_current,
        )
        store = _store_with_projected_table(table)
        reopened = MagicMock()
        reopened.count_rows.return_value = candidate
        db = MagicMock()
        db.open_table.return_value = reopened
        store._db = db

        result = store.recover_to_last_working_version(dry_run=dry_run)

        assert result["candidate_version"] == candidate
        assert result["current_version"] == 3
        assert result["current_rows"] == 3
        assert result["healthy"] is healthy_current
        assert result["recovered"] is (not dry_run and candidate is not None)
        assert result["dry_run"] is dry_run
        assert table.version == 3
        if candidate is None:
            assert table.checked_out == []
            assert table.latest_checkouts == 0
        else:
            assert result["candidate_rows"] == candidate
            assert result["discarded_versions"] == list(range(candidate + 1, 4))
            assert table.checked_out == ([2] if candidate == 2 else [2, 1])
            assert table.latest_checkouts == 1
            assert candidate in table.head_calls
            assert candidate in table.scan_versions
            assert all(columns == ["wing", "room"] for columns in table.calls)
            if dry_run:
                assert result["checked_versions"] == table.checked_out
        if transient_count:
            assert table.count_calls[2] == 1
            assert table.count_calls[1] == 0
        if dry_run or candidate is None:
            assert table.restored == []
            db.open_table.assert_not_called()
            reopened.count_rows.assert_not_called()
            assert store._table is table
        else:
            assert table.restored == [candidate]
            db.open_table.assert_called_once_with("mempalace_drawers")
            reopened.count_rows.assert_called_once_with()
            assert store._table is reopened
            assert result["restored_to"] == candidate
            assert result["rows_after"] == candidate

    def test_health_check_uses_projected_scan_for_metadata_probe(self):
        table = _ProjectedTable(
            [
                {"wing": "test", "room": "general", "vector": [1.0]},
                {"wing": "test", "room": "backend", "vector": [2.0]},
            ]
        )
        store = _store_with_projected_table(table)

        report = store.health_check()

        assert report["ok"] is True
        assert report["total_rows"] == 2
        assert report["errors"] == []
        assert table.calls == [["wing", "room"]]

    def test_health_check_projected_scan_failure_is_structured_error(self):
        table = _ProjectedTable(
            [{"wing": "test", "room": "general", "vector": [1.0]}],
            fail_on_columns={"room"},
        )
        store = _store_with_projected_table(table)

        report = store.health_check()

        assert report["ok"] is False
        assert report["total_rows"] == 1
        assert report["errors"] == [
            {
                "probe": "count_by_pair",
                "kind": "other",
                "message": "missing projected column",
            }
        ]
        assert table.calls == [["wing", "room"]]

    def test_recover_dry_run_uses_projected_scan_for_version_probe(self):
        class _DamagedCurrentVersion(_ProjectedTable):
            def scanner(self, *, columns):
                if not self.checked_out:  # the current version is the damaged one
                    self.calls.append(list(columns))
                    raise RuntimeError("lance error: Not found: data/lost.lance")
                return super().scanner(columns=columns)

        table = _DamagedCurrentVersion(
            [{"wing": "test", "room": "general", "vector": [1.0]}],
            versions=[{"version": 1}, {"version": 2}],
        )
        store = _store_with_projected_table(table)

        result = store.recover_to_last_working_version(dry_run=True)

        assert result["recovered"] is False
        assert result["healthy"] is False
        assert result["candidate_version"] == 1
        assert result["candidate_rows"] == 1
        assert result["current_rows"] == 1
        assert result["discarded_versions"] == [2]
        assert result["checked_versions"] == [1]
        assert table.checked_out == [1]
        assert table.latest_checkouts == 1
        assert table.calls == [["wing", "room"], ["wing", "room"]]

    def test_recover_healthy_current_version_is_a_no_op(self):
        """A healthy palace is never rolled back: the newest write must survive."""
        table = _ProjectedTable(
            [{"wing": "test", "room": "general", "vector": [1.0]}],
            versions=[{"version": 1}, {"version": 2}],
        )
        store = _store_with_projected_table(table)

        result = store.recover_to_last_working_version(dry_run=False)

        assert result["healthy"] is True
        assert result["recovered"] is False
        assert result["candidate_version"] is None
        assert result["current_version"] == 2
        assert result["current_rows"] == 1
        assert table.checked_out == []

    def test_health_check_projected_scan_fallback_without_scanner(self):
        table = _FallbackProjectedTable(
            [
                {"wing": "test", "room": "general", "vector": [1.0]},
                {"wing": "test", "room": "backend", "vector": [2.0]},
            ]
        )
        store = _store_with_projected_table(table)

        report = store.health_check()

        assert report["ok"] is True
        assert report["total_rows"] == 2
        assert report["errors"] == []
        assert table.calls == [["wing", "room"]]

    def test_health_check_reports_duplicate_ids_and_chunks_as_a_warning(self, palace_path):
        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)
        store.add(
            ids=["dup_a", "dup_b", "note"],
            documents=["chunk zero", "chunk one", "a manual note"],
            metadatas=[
                {"wing": "w", "room": "r", "source_file": "/p/a.py", "chunk_index": 0},
                {"wing": "w", "room": "r", "source_file": "/p/a.py", "chunk_index": 1},
                {"wing": "w", "room": "notes"},
            ],
        )
        clean = store.health_check()
        assert clean["duplicates"] == {
            "rows": 3,
            "distinct_ids": 3,
            "duplicate_id_rows": 0,
            "duplicate_chunk_rows": 0,
        }
        assert not any(w["probe"] == "duplicates" for w in clean["warnings"])

        # A palace written before ids were unique: every row stored twice.
        table = store._table
        assert table is not None
        table.add(table.to_arrow())
        report = store.health_check()

        assert report["ok"] is True  # still usable: a warning, not an error
        assert report["total_rows"] == 6
        assert report["duplicates"] == {
            "rows": 6,
            "distinct_ids": 3,
            "duplicate_id_rows": 3,
            "duplicate_chunk_rows": 2,  # the manual note has no source file
        }
        [warning] = [w for w in report["warnings"] if w["probe"] == "duplicates"]
        assert warning["kind"] == "duplicates"
        assert f"--palace {palace_path} mine <dir> --full" in warning["message"]

    def test_health_check_healthy_palace_returns_ok(self, palace_path):
        """AC-1: health_check() on a healthy palace returns ok=True, no errors."""
        from mempalace_code.storage import LanceStore

        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)
        store.add(
            ids=["hc1", "hc2"],
            documents=["health check drawer one", "health check drawer two"],
            metadatas=[
                {"wing": "test", "room": "general"},
                {"wing": "test", "room": "backend"},
            ],
        )

        report = store.health_check()

        assert report["ok"] is True
        assert report["total_rows"] == 2
        assert report["current_version"] is not None
        assert report["errors"] == []
        assert "warnings" in report  # warnings key always present

    def test_health_check_corrupt_store_returns_ok_false(self, palace_path):
        """AC-2: health_check() on a store with a missing fragment returns ok=False."""
        from mempalace_code.storage import LanceStore

        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)
        store.add(
            ids=["hc_bad1", "hc_bad2"],
            documents=["corrupt test drawer one content", "corrupt test drawer two content"],
            metadatas=[
                {"wing": "test", "room": "general"},
                {"wing": "test", "room": "backend"},
            ],
        )

        # Record current fragment files, then corrupt one
        files_before = set()
        renamed = _corrupt_newest_fragment(palace_path, files_before)
        if renamed is None:
            pytest.skip("No data files found to corrupt — LanceDB layout may have changed")

        # Re-open the store so the handle is fresh (sees missing fragment)
        store2 = open_store(palace_path, create=False)
        assert isinstance(store2, LanceStore)

        report = store2.health_check()

        assert report["ok"] is False
        assert len(report["errors"]) >= 1
        kinds = {e["kind"] for e in report["errors"]}
        assert kinds & {"fragment_missing", "read_failed", "other"}, (
            f"Expected a recognized error kind, got: {kinds}"
        )

    def test_health_check_list_versions_failure_does_not_set_ok_false(
        self, palace_path, monkeypatch
    ):
        """F-1 regression: list_versions() failure must NOT cause ok=False (false-positive degraded)."""
        from mempalace_code.storage import LanceStore

        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)
        store.add(
            ids=["hc_lv1"],
            documents=["list versions failure test drawer content"],
            metadatas=[{"wing": "test", "room": "general"}],
        )

        def _broken_list_versions():
            raise RuntimeError("version metadata unavailable")

        monkeypatch.setattr(
            type(store._table), "list_versions", lambda _self: _broken_list_versions()
        )

        report = store.health_check()

        assert report["ok"] is True, "list_versions failure must not set ok=False"
        assert report["errors"] == [], "list_versions failure must not appear in errors"
        assert len(report["warnings"]) >= 1, "list_versions failure must appear in warnings"
        assert report["warnings"][0]["probe"] == "list_versions"

    def test_recover_dry_run_reports_candidate_and_does_not_mutate(self, palace_path):
        """AC-3: recover_to_last_working_version(dry_run=True) reports candidate, leaves store unchanged."""
        from mempalace_code.storage import LanceStore

        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)

        # Phase 1: add data, snapshot fragment list
        store.add(
            ids=["rv1", "rv2"],
            documents=[
                "version one drawer for rollback test content",
                "another version one drawer for rollback test",
            ],
            metadatas=[
                {"wing": "test", "room": "general"},
                {"wing": "test", "room": "general"},
            ],
        )
        files_after_phase1 = _find_data_files(palace_path)

        # Phase 2: add more data, creating a new version with new fragments
        store.add(
            ids=["rv3", "rv4"],
            documents=[
                "version two drawer for rollback test here",
                "another version two drawer for rollback test",
            ],
            metadatas=[
                {"wing": "test", "room": "backend"},
                {"wing": "test", "room": "backend"},
            ],
        )

        versions_before = store._table.list_versions()  # type: ignore[reportOptionalMemberAccess]  # reason: test fixture ensures _table is initialized before checking list_versions
        if len(versions_before) < 2:
            pytest.skip("LanceDB did not create multiple versions — cannot test rollback")

        current_version_before = versions_before[-1]["version"]

        # Corrupt a fragment from phase 2
        renamed = _corrupt_newest_fragment(palace_path, files_after_phase1)
        if renamed is None:
            pytest.skip("Could not identify new fragment from phase 2")

        # Re-open with fresh handle
        corrupt_store = open_store(palace_path, create=False)
        assert isinstance(corrupt_store, LanceStore)

        result = corrupt_store.recover_to_last_working_version(dry_run=True)

        # dry_run: recovered=False, candidate_version set
        assert result["dry_run"] is True
        assert result["recovered"] is False
        # Current version must be unchanged
        versions_after = corrupt_store._table.list_versions()  # type: ignore[reportOptionalMemberAccess]  # reason: test fixture ensures _table is initialized before checking list_versions
        current_version_after = versions_after[-1]["version"]
        assert current_version_after == current_version_before, (
            f"dry_run=True must not mutate the table: version changed "
            f"{current_version_before} -> {current_version_after}"
        )
        # Should have found a candidate (the healthy phase-1 version)
        if result.get("candidate_version") is None:
            pytest.skip("No healthy prior version found — phase-1 fragments may also be missing")

    def test_recover_live_restores_readable_version(self, palace_path):
        """AC-4: recover_to_last_working_version(dry_run=False) restores a healthy version."""
        from mempalace_code.storage import LanceStore

        store = open_store(palace_path, create=True)
        assert isinstance(store, LanceStore)

        # Phase 1: add data
        store.add(
            ids=["live1", "live2"],
            documents=[
                "live recovery test drawer one content here",
                "live recovery test drawer two content here",
            ],
            metadatas=[
                {"wing": "test", "room": "general"},
                {"wing": "test", "room": "general"},
            ],
        )
        files_after_phase1 = _find_data_files(palace_path)
        _ = store._table.list_versions()  # type: ignore[reportOptionalMemberAccess]  # reason: test fixture ensures _table is initialized before checking list_versions  # snapshot for timing reference (unused)

        # Phase 2: add more data
        store.add(
            ids=["live3", "live4"],
            documents=[
                "live recovery test drawer three content here",
                "live recovery test drawer four content here",
            ],
            metadatas=[
                {"wing": "test", "room": "backend"},
                {"wing": "test", "room": "backend"},
            ],
        )

        if len(store._table.list_versions()) < 2:  # type: ignore[reportOptionalMemberAccess]  # reason: test fixture ensures _table is initialized before checking list_versions
            pytest.skip("LanceDB did not create multiple versions")

        # Corrupt a phase-2 fragment
        renamed = _corrupt_newest_fragment(palace_path, files_after_phase1)
        if renamed is None:
            pytest.skip("Could not identify new fragment from phase 2")

        # Re-open
        corrupt_store = open_store(palace_path, create=False)
        assert isinstance(corrupt_store, LanceStore)

        # Sanity: health_check should be degraded before recovery
        pre_report = corrupt_store.health_check()
        if pre_report["ok"]:
            pytest.skip("Corruption simulation did not cause health_check to fail — skipping")

        result = corrupt_store.recover_to_last_working_version(dry_run=False)

        if result.get("recovered"):
            assert "restored_to" in result
            assert result["rows_after"] >= 1
            # Post-recovery health check must pass
            post_report = corrupt_store.health_check()
            assert post_report["ok"] is True, (
                f"health_check() still failing after recovery: {post_report['errors']}"
            )
        else:
            # No healthy version found — acceptable if phase-1 fragments were also affected
            pytest.skip(
                f"No recoverable version found: {result.get('message') or result.get('walk_errors')}"
            )


# =============================================================================
# $in filtering in iter_all (STORE-WHERE-ARROW-IN)
# =============================================================================


class TestIterAllIn:
    """Verify that $in filtering works correctly via iter_all()."""

    def _make_store(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["a1", "a2", "b1", "b2", "c1"],
            documents=["doc a1", "doc a2", "doc b1", "doc b2", "doc c1"],
            metadatas=[
                {"wing": "alpha", "room": "general"},
                {"wing": "alpha", "room": "notes"},
                {"wing": "beta", "room": "general"},
                {"wing": "beta", "room": "notes"},
                {"wing": "gamma", "room": "general"},
            ],
        )
        return store

    def _ids(self, store, where):
        batches = list(store.iter_all(where=where))
        return {row["id"] for batch in batches for row in batch}

    def test_in_matches_multiple_values(self, palace_path):
        store = self._make_store(palace_path)
        result = self._ids(store, {"wing": {"$in": ["alpha", "beta"]}})
        assert result == {"a1", "a2", "b1", "b2"}

    def test_in_matches_single_value(self, palace_path):
        store = self._make_store(palace_path)
        result = self._ids(store, {"wing": {"$in": ["gamma"]}})
        assert result == {"c1"}

    def test_in_empty_list_returns_no_rows(self, palace_path):
        store = self._make_store(palace_path)
        result = self._ids(store, {"wing": {"$in": []}})
        assert result == set()

    def test_in_no_matching_values_returns_empty(self, palace_path):
        store = self._make_store(palace_path)
        result = self._ids(store, {"wing": {"$in": ["delta", "epsilon"]}})
        assert result == set()

    def test_in_combined_with_eq(self, palace_path):
        """$in on wing AND equality on room narrows results further."""
        store = self._make_store(palace_path)
        result = self._ids(
            store, {"$and": [{"wing": {"$in": ["alpha", "beta"]}}, {"room": "general"}]}
        )
        assert result == {"a1", "b1"}


# =============================================================================
# storage_stats() and cleanup_stale_fragments() (STORAGE-LANCE-STALE-FRAGMENT-CLEANUP)
# =============================================================================


class _OptimizableTable(_ProjectedTable):
    """Fake Lance table that also captures optimize() calls."""

    def __init__(self, rows, *, versions=None):
        super().__init__(rows, versions=versions)
        self.optimize_calls = []

    def optimize(self, *, cleanup_older_than=None, delete_unverified=False, retrain=False):
        self.optimize_calls.append(
            {
                "cleanup_older_than": cleanup_older_than,
                "delete_unverified": delete_unverified,
            }
        )

    def search(self):
        return _ProjectedSearch(self)


class _ReopenDB:
    def __init__(self, table=None, error=None):
        self.table = table
        self.error = error
        self.open_calls = 0

    def open_table(self, name):
        self.open_calls += 1
        if self.error is not None:
            raise self.error
        return self.table


class _MergeInsertBuilder:
    def __init__(self, table):
        self.table = table

    def when_matched_update_all(self):
        return self

    def when_not_matched_insert_all(self):
        return self

    def when_not_matched_by_source_delete(self, condition):
        self.table.delete_condition = condition
        return self

    def execute(self, rows):
        self.table.execute_calls += 1
        if self.table.error is not None:
            raise self.table.error
        self.table.rows.extend(rows)


class _MergeInsertTable:
    def __init__(self, error=None, rows=None):
        self.error = error
        self.execute_calls = 0
        self.rows = list(rows or [])
        self.delete_condition = None

    def merge_insert(self, on):
        self.on = on
        return _MergeInsertBuilder(self)


def _replacement_store(table):
    store = LanceStore.__new__(LanceStore)
    store._read_only = False
    store._table = table
    store._embed = lambda texts: [[float(index)] for index, _ in enumerate(texts)]
    return store


def test_replace_source_uses_one_scoped_composite_merge():
    table = _MergeInsertTable()
    store = _replacement_store(table)
    events = []
    original_merge_insert = table.merge_insert
    store._embed = lambda texts: (
        events.append("embed") or [[float(index)] for index, _ in enumerate(texts)]
    )
    table.merge_insert = lambda on: events.append("merge") or original_merge_insert(on)

    store.replace_source(
        "/tmp/conversation's.json",
        "team's-wing",
        ["drawer-1", "drawer-2"],
        ["first replacement", "second replacement"],
        [
            {
                "source_file": "/tmp/conversation's.json",
                "wing": "team's-wing",
                "room": "r",
                "ingest_mode": "convos",
            },
            {
                "source_file": "/tmp/conversation's.json",
                "wing": "team's-wing",
                "room": "r",
                "ingest_mode": "convos",
            },
        ],
    )

    assert table.on == ["id", "source_file", "wing"]
    assert events == ["embed", "merge"]
    assert table.execute_calls == 1
    assert table.delete_condition == (
        "source_file = '/tmp/conversation''s.json' AND wing = 'team''s-wing'"
        " AND ingest_mode = 'convos' AND NOT (chunker_strategy IN ('manual_v1', 'diary_v1'))"
    )
    assert [row["id"] for row in table.rows] == ["drawer-1", "drawer-2"]


def test_replace_source_requires_one_ingest_mode_so_manual_rows_stay_out_of_scope():
    table = _MergeInsertTable()
    store = _replacement_store(table)

    with pytest.raises(ValueError, match="one non-empty ingest_mode"):
        store.replace_source(
            "/tmp/conversation.json",
            "expected-wing",
            ["drawer-1"],
            ["replacement"],
            [{"source_file": "/tmp/conversation.json", "wing": "expected-wing", "room": "r"}],
        )

    assert table.execute_calls == 0


def test_replace_source_rejects_scope_mismatch_before_merge():
    table = _MergeInsertTable()
    store = _replacement_store(table)

    with pytest.raises(ValueError, match="exact source_file and wing"):
        store.replace_source(
            "/tmp/conversation.json",
            "expected-wing",
            ["drawer-1"],
            ["replacement"],
            [
                {
                    "source_file": "/tmp/conversation.json",
                    "wing": "wrong-wing",
                    "room": "r",
                }
            ],
        )

    assert table.execute_calls == 0
    assert table.rows == []


def test_replace_source_failure_reraises_without_retry_for_non_fragment_error():
    prior_rows = [{"id": "prior", "text": "last committed source state"}]
    table = _MergeInsertTable(error=RuntimeError("merge rejected"), rows=prior_rows)
    store = _replacement_store(table)

    with pytest.raises(RuntimeError, match="merge rejected"):
        store.replace_source(
            "/tmp/conversation.json",
            "expected-wing",
            ["drawer-1"],
            ["replacement"],
            [
                {
                    "source_file": "/tmp/conversation.json",
                    "wing": "expected-wing",
                    "room": "r",
                    "ingest_mode": "convos",
                }
            ],
        )

    assert table.execute_calls == 1
    assert table.rows == prior_rows


def test_replace_source_missing_fragment_reopens_and_retries_once():
    stale_table = _MergeInsertTable(error=RuntimeError("Not found: data/missing.lance"))
    fresh_table = _MergeInsertTable()
    store = _replacement_store(stale_table)
    store._db = _ReopenDB(table=fresh_table)  # type: ignore[reportAttributeAccessIssue]  # reason: fault-injection fake only needs open_table for this path

    store.replace_source(
        "/tmp/conversation.json",
        "expected-wing",
        ["drawer-1"],
        ["replacement"],
        [
            {
                "source_file": "/tmp/conversation.json",
                "wing": "expected-wing",
                "room": "r",
                "ingest_mode": "convos",
            }
        ],
    )

    assert stale_table.execute_calls == 1
    assert fresh_table.execute_calls == 1
    assert store._table is fresh_table


def test_replace_source_rejects_empty_rows_before_mutation():
    prior_rows = [{"id": "prior", "text": "last committed source state"}]
    table = _MergeInsertTable(rows=prior_rows)
    store = _replacement_store(table)

    with pytest.raises(ValueError, match="at least one replacement row"):
        store.replace_source("/tmp/conversation.json", "expected-wing", [], [], [])

    assert table.execute_calls == 0
    assert table.rows == prior_rows


class TestStorageStats:
    def test_keys_present_and_non_negative(self, palace_path):
        """storage_stats() returns all expected keys with non-negative values."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["s1"],
            documents=["storage stats test content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )
        s = store.storage_stats()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.storage_stats; method exists on concrete type
        for key in (
            "version_count",
            "logical_bytes",
            "on_disk_bytes",
            "current_data_files",
            "on_disk_data_files",
            "current_deletion_files",
            "on_disk_deletion_files",
            "estimated_reclaimable_bytes",
        ):
            assert key in s, f"missing key: {key}"
            assert isinstance(s[key], int), f"{key} must be int, got {type(s[key])}"
            assert s[key] >= 0, f"{key} must be >= 0, got {s[key]}"

    def test_version_count_increments_on_add(self, palace_path):
        """version_count reflects the actual number of Lance versions."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["v1"],
            documents=["version one drawer content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )
        v1 = store.storage_stats()["version_count"]  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.storage_stats; method exists on concrete type
        store.add(
            ids=["v2"],
            documents=["version two drawer content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )
        v2 = store.storage_stats()["version_count"]  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.storage_stats; method exists on concrete type
        assert v2 > v1

    def test_on_disk_bytes_positive_after_add(self, palace_path):
        """on_disk_bytes > 0 after at least one drawer is added."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["od1"],
            documents=["on disk bytes test content here"],
            metadatas=[{"wing": "w", "room": "r"}],
        )
        assert store.storage_stats()["on_disk_bytes"] > 0  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.storage_stats; method exists on concrete type

    def test_none_table_returns_zeros(self):
        """An absent table has zero metrics and unknown compaction state."""
        store = LanceStore.__new__(LanceStore)
        store._table = None
        store._table_dir = "/nonexistent/path"
        s = store.storage_stats()
        assert s.pop("latest_version_compact") is None
        for key, val in s.items():
            assert val == 0, f"{key} should be 0 for None table, got {val}"

    def test_logical_bytes_from_version_metadata(self):
        """storage_stats() extracts logical_bytes from list_versions() metadata."""
        table = _OptimizableTable(
            [{"wing": "w", "room": "r"}],
            versions=[
                {
                    "version": 1,
                    "metadata": {
                        "total_files_size": "12345",
                        "total_data_files": "3",
                        "total_deletion_files": "1",
                    },
                }
            ],
        )
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"
        s = store.storage_stats()
        assert s["logical_bytes"] == 12345
        assert s["current_data_files"] == 3
        assert s["current_deletion_files"] == 1
        assert s["version_count"] == 1

    def test_health_check_includes_storage_section(self, palace_path):
        """health_check() response includes storage section with expected keys (AC-5)."""
        store = open_store(palace_path, create=True)
        store.add(
            ids=["hcs1"],
            documents=["health check storage section test content"],
            metadatas=[{"wing": "w", "room": "r"}],
        )
        report = store.health_check()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.health_check; method exists on concrete type
        assert "storage" in report
        s = report["storage"]
        for key in (
            "version_count",
            "logical_bytes",
            "on_disk_bytes",
            "estimated_reclaimable_bytes",
        ):
            assert key in s, f"health_check storage missing key: {key}"


def _prunable_versions():
    """Versions whose oldest entry is past both the day window and the reader grace."""
    now = datetime.now(UTC)
    return [
        {"version": 1, "timestamp": now - timedelta(days=9)},
        {"version": 2, "timestamp": now - timedelta(hours=1)},
        {"version": 3, "timestamp": now},
    ]


class TestCleanupStaleFragments:
    def test_fresh_default_cleanup_is_stable_no_op(self):
        now = datetime.now(UTC)
        table = _OptimizableTable(
            [{"wing": "w", "room": "r"}],
            versions=[
                {"version": 1, "timestamp": now - timedelta(hours=1)},
                {"version": 2, "timestamp": now},
            ],
        )
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        first = store.cleanup_stale_fragments()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type
        second = store.cleanup_stale_fragments()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type

        assert table.optimize_calls == []
        assert first == second
        assert first == {
            "ok": True,
            "rows_before": 1,
            "rows_after": 1,
            "freed_bytes": 0,
            "version_count_before": 2,
            "version_count_after": 2,
            "estimated_reclaimable_bytes_before": 0,
            "estimated_reclaimable_bytes_after": 0,
            "cleanup_older_than_days": 7,
            "delete_unverified": False,
            "versions_kept_for_readers": 0,
        }

    def test_default_params_passed_to_optimize(self):
        """AC-2: Default cleanup compacts keeping every version, then prunes with timedelta(7)."""
        table = _OptimizableTable([{"wing": "w", "room": "r"}], versions=_prunable_versions())
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        store.cleanup_stale_fragments(older_than_days=7, unsafe_now=False)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type

        assert len(table.optimize_calls) == 2
        assert table.optimize_calls[0]["cleanup_older_than"] >= timedelta(days=365)
        call = table.optimize_calls[1]
        assert call["cleanup_older_than"] == timedelta(days=7)
        assert call["delete_unverified"] is False

    def test_previous_current_version_is_spared_even_when_old(self):
        """A version that stopped being current just now stays, however old it is."""
        now = datetime.now(UTC)
        table = _OptimizableTable(
            [{"wing": "w", "room": "r"}],
            versions=[
                {"version": 1, "timestamp": now - timedelta(days=30)},
                {"version": 2, "timestamp": now},
            ],
        )
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        result = store.cleanup_stale_fragments(older_than_days=7)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type

        assert result["ok"] is True
        assert table.optimize_calls == []

    @pytest.mark.parametrize("timestamp", [None, "not-a-timestamp"])
    def test_unknown_timestamp_prunes_nothing(self, timestamp):
        """Without usable timestamps no version can be proven unused by readers."""
        table = _OptimizableTable(
            [{"wing": "w", "room": "r"}],
            versions=[
                {"version": 1, "timestamp": timestamp},
                {"version": 2, "timestamp": datetime.now(UTC)},
            ],
        )
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        result = store.cleanup_stale_fragments()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type

        assert result["ok"] is True
        assert table.optimize_calls == []

    def test_zero_day_cleanup_spares_versions_inside_reader_grace(self):
        """older_than_days=0 (the post-optimize cleanup) keeps just-superseded versions."""
        table = _OptimizableTable(
            [{"wing": "w", "room": "r"}],
            versions=[
                {"version": 1, "timestamp": datetime.now(UTC)},
                {"version": 2, "timestamp": datetime.now(UTC)},
            ],
        )
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        result = store.cleanup_stale_fragments(older_than_days=0)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type

        assert result["ok"] is True
        assert table.optimize_calls == []

    def test_zero_day_cleanup_prunes_only_versions_superseded_before_the_grace(self):
        """The prune cutoff stops at the newest version created before the reader grace."""
        now = datetime.now(UTC)
        table = _OptimizableTable(
            [{"wing": "w", "room": "r"}],
            versions=[
                {"version": 1, "timestamp": now - timedelta(hours=2)},
                {"version": 2, "timestamp": now - timedelta(hours=1)},
                {"version": 3, "timestamp": now - timedelta(seconds=20)},
                {"version": 4, "timestamp": now},
            ],
        )
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        result = store.cleanup_stale_fragments(older_than_days=0)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type

        assert result["ok"] is True
        prune = table.optimize_calls[-1]["cleanup_older_than"]
        # Version 2 (current until 20 s ago) must survive; version 1 may go.
        assert timedelta(hours=1) < prune < timedelta(hours=2)
        assert table.optimize_calls[-1]["delete_unverified"] is False

    def test_unsafe_now_passes_zero_timedelta_and_delete_unverified(self):
        """AC-3: unsafe_now=True passes cleanup_older_than=timedelta(0) and delete_unverified=True."""
        table = _OptimizableTable(
            [{"wing": "w", "room": "r"}],
            versions=[
                {
                    "version": 1,
                    "metadata": {
                        "total_files_size": "0",
                        "total_data_files": "1",
                        "total_deletion_files": "0",
                    },
                }
            ],
        )
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        store.cleanup_stale_fragments(unsafe_now=True)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type

        assert len(table.optimize_calls) == 1
        call = table.optimize_calls[0]
        assert call["cleanup_older_than"] == timedelta(0)
        assert call["delete_unverified"] is True

    def test_result_records_delete_unverified_flag(self):
        """cleanup_stale_fragments returns delete_unverified=True when unsafe_now=True."""
        table = _OptimizableTable(
            [{"wing": "w", "room": "r"}],
            versions=[
                {
                    "version": 1,
                    "metadata": {
                        "total_files_size": "0",
                        "total_data_files": "1",
                        "total_deletion_files": "0",
                    },
                }
            ],
        )
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        result = store.cleanup_stale_fragments(unsafe_now=True)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type
        assert result["delete_unverified"] is True

        result2 = store.cleanup_stale_fragments(unsafe_now=False)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type
        assert result2["delete_unverified"] is False

    def test_lance_module_not_found_raises_dependency_error(self):
        """AC-4: ModuleNotFoundError with 'lance' raises LanceStoreDependencyError with install hint."""
        from mempalace_code.storage import LanceStoreDependencyError

        table = _OptimizableTable([{"wing": "w", "room": "r"}], versions=_prunable_versions())

        def _raise(*args, **kwargs):
            raise ModuleNotFoundError("No module named 'lance'")

        table.optimize = _raise

        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        with pytest.raises(LanceStoreDependencyError) as exc_info:
            store.cleanup_stale_fragments()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type

        msg = str(exc_info.value)
        assert "upgrade" in msg.lower() or "install" in msg.lower()

    def test_pylance_module_not_found_raises_dependency_error(self):
        """AC-4: ModuleNotFoundError with 'pylance' also raises LanceStoreDependencyError."""
        from mempalace_code.storage import LanceStoreDependencyError

        table = _OptimizableTable([{"wing": "w", "room": "r"}], versions=_prunable_versions())

        def _raise(*args, **kwargs):
            raise ImportError("cannot import name 'pylance'")

        table.optimize = _raise

        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        with pytest.raises(LanceStoreDependencyError):
            store.cleanup_stale_fragments()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type

    def test_none_table_returns_ok_false(self):
        """cleanup_stale_fragments() on None table returns ok=False without raising."""
        store = LanceStore.__new__(LanceStore)
        store._table = None
        store._table_dir = "/nonexistent/path"

        result = store.cleanup_stale_fragments()
        assert result["ok"] is False
        assert "error" in result

    def test_optimize_exception_returns_ok_false(self):
        """optimize() raising a generic exception returns ok=False in result dict."""
        table = _OptimizableTable([{"wing": "w", "room": "r"}], versions=_prunable_versions())

        def _raise(*args, **kwargs):
            raise RuntimeError("disk full")

        table.optimize = _raise

        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: test injects a fault-injection mock for _table; runtime type is protocol-compatible
        store._table_dir = "/nonexistent/path"

        result = store.cleanup_stale_fragments()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type
        assert result["ok"] is False
        assert "disk full" in result.get("error", "")
        assert result["version_count_after"] is None  # unknown, never a fake 0

    def test_reopen_failure_before_cleanup_refuses_without_mutation(self):
        """A failed fresh handle must refuse cleanup before it can mutate the table."""
        table = _OptimizableTable([{"wing": "w", "room": "r"}], versions=_prunable_versions())
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: fault-injection fake
        store._table_dir = "/nonexistent/path"
        store._db = _ReopenDB(error=RuntimeError("missing fragment after cleanup"))  # type: ignore[reportAttributeAccessIssue]  # reason: fault-injection fake only needs open_table for this path

        result = store.cleanup_stale_fragments()  # type: ignore[reportAttributeAccessIssue]  # reason: open_store returns Store; cleanup_stale_fragments is LanceStore-only

        assert result["ok"] is False
        assert "Version cleanup refused: missing fragment after cleanup" in result["error"]
        assert not table.optimize_calls
        assert store._db.open_calls == 1  # type: ignore[reportAttributeAccessIssue]  # reason: _db is a _ReopenDB test double; open_calls is a test-only tracking attribute

    def test_reopen_failure_after_cleanup_returns_ok_false(self, monkeypatch):
        """Post-mutation verification failure stays distinct from pre-cleanup refusal."""
        table = _OptimizableTable([{"wing": "w", "room": "r"}], versions=_prunable_versions())
        store = LanceStore.__new__(LanceStore)
        store._table = table  # type: ignore[reportAttributeAccessIssue]  # reason: phase-specific fault injection
        store._table_dir = "/nonexistent/path"
        database = _ReopenDB(table=table)
        store._db = database  # type: ignore[reportAttributeAccessIssue]  # reason: phase-specific fault injection
        calls = []

        def open_table(name):
            calls.append(name)
            if len(calls) == 2:
                raise RuntimeError("missing fragment after cleanup")
            return table

        monkeypatch.setattr(database, "open_table", open_table)
        result = store.cleanup_stale_fragments()
        assert result["ok"] is False
        assert "Could not reopen table after cleanup" in result["error"]
        assert table.optimize_calls
        assert len(calls) == 2

    def test_real_store_preserves_rows_and_reduces_versions(self, palace_path):
        """AC-1: cleanup on a real store with stale versions preserves rows; freed_bytes>0 or version_count decreases."""
        store = open_store(palace_path, create=True)
        for i in range(3):
            store.add(
                ids=[f"cl{i}"],
                documents=[f"cleanup integration test drawer number {i} content"],
                metadatas=[{"wing": "w", "room": "r"}],
            )
        rows_before = store.count()

        before = store.storage_stats()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.storage_stats; method exists on concrete type
        result = store.cleanup_stale_fragments(older_than_days=0, unsafe_now=True)  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type
        after = store.storage_stats()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.storage_stats; method exists on concrete type

        assert result["ok"] is True
        assert result["rows_before"] == rows_before
        assert result["rows_after"] == rows_before
        assert result["version_count_before"] == before["version_count"]
        assert result["version_count_after"] == after["version_count"]
        assert result["estimated_reclaimable_bytes_before"] == before["estimated_reclaimable_bytes"]
        assert result["estimated_reclaimable_bytes_after"] == after["estimated_reclaimable_bytes"]
        assert result["freed_bytes"] == max(0, before["on_disk_bytes"] - after["on_disk_bytes"])
        # Either versions decreased or bytes were freed (LanceDB version-dependent)
        freed_or_compacted = (
            result["freed_bytes"] > 0
            or result["version_count_after"] < result["version_count_before"]
        )
        assert freed_or_compacted, f"Expected freed_bytes>0 or version_count decrease; got {result}"
        # Post-cleanup reads must succeed
        post = store.get(limit=10)
        assert len(post["ids"]) == rows_before

    def test_real_fresh_default_cleanup_is_idempotent(self, palace_path):
        store = open_store(palace_path, create=True)
        store.add(
            ids=["fresh-1", "fresh-2"],
            documents=["first fresh cleanup row", "second fresh cleanup row"],
            metadatas=[{"wing": "w", "room": "r"}, {"wing": "w", "room": "r"}],
        )
        before = store.storage_stats()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.storage_stats; method exists on concrete type

        first = store.cleanup_stale_fragments()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type
        after_first = store.storage_stats()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.storage_stats; method exists on concrete type
        second = store.cleanup_stale_fragments()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.cleanup_stale_fragments; method exists on concrete type
        after_second = store.storage_stats()  # type: ignore[reportAttributeAccessIssue]  # reason: test probes LanceStore.storage_stats; method exists on concrete type

        assert first["ok"] is True
        assert second["ok"] is True
        assert first["rows_before"] == first["rows_after"] == 2
        assert second["rows_before"] == second["rows_after"] == 2
        assert first["freed_bytes"] == second["freed_bytes"] == 0
        assert first["version_count_before"] == first["version_count_after"]
        assert second["version_count_before"] == second["version_count_after"]
        assert before == after_first == after_second
        assert first == second
        assert store.get(limit=10)["ids"] == ["fresh-1", "fresh-2"]


@pytest.mark.parametrize("drawer_id", ["O'Brien", "x') OR true --", "back\\slash'quote"])
def test_literal_id_get_delete_preserves_neighbors(palace_path, drawer_id):
    store = open_store(palace_path)
    store.add(
        ids=[drawer_id, "neighbor"],
        documents=["literal target", "untouched neighbor"],
        metadatas=[{"wing": "test", "room": "test"}] * 2,
    )
    assert store.get(ids=[drawer_id])["ids"] == [drawer_id]
    assert store.delete([drawer_id]) == 1
    assert store.get(ids=[drawer_id])["ids"] == []
    assert store.get(ids=["neighbor"], include=["documents"])["documents"] == ["untouched neighbor"]


@pytest.mark.parametrize("include_vectors", [False, True])
def test_iter_all_uses_bounded_projected_reader(palace_path, monkeypatch, include_vectors):
    store = open_store(palace_path)
    store.add(
        ids=["a", "b", "c"],
        documents=["one", "two", "three"],
        metadatas=[{"wing": "target"}, {"wing": "other"}, {"wing": "target"}],
    )
    table = store._table
    assert table is not None

    def refuse_full_materialization(*args, **kwargs):
        raise AssertionError("iter_all must not materialize the table")

    monkeypatch.setattr(type(table), "to_arrow", refuse_full_materialization)
    batches = list(
        store.iter_all(where={"wing": "target"}, batch_size=1, include_vectors=include_vectors)
    )
    assert len(batches) == 2
    assert all(len(batch) == 1 for batch in batches)
    assert {row["id"] for batch in batches for row in batch} == {"a", "c"}
    assert all(("vector" in row) is include_vectors for batch in batches for row in batch)


@pytest.mark.parametrize(
    "where", [{"wing": {"$in": ["test", 1]}}, {"wing": {"$unsupported": "test"}}]
)
def test_iter_all_rejects_filters_as_input_errors(palace_path, where):
    store = open_store(palace_path)
    store.add(ids=["a"], documents=["row"], metadatas=[{"wing": "test"}])
    with pytest.raises(ValueError, match="not mixed|unsupported where operator"):
        list(store.iter_all(where=where))


def test_iter_all_retains_storage_error_guard(palace_path, monkeypatch):
    from mempalace_code.storage import PalaceReadError

    store = open_store(palace_path)
    store.add(ids=["a"], documents=["row"], metadatas=[{"wing": "test"}])
    table = store._table
    assert table is not None

    def unreadable(*args, **kwargs):
        raise OSError("injected unreadable table")

    monkeypatch.setattr(type(table), "search", unreadable)
    with pytest.raises(PalaceReadError, match="injected unreadable table"):
        list(store.iter_all())
