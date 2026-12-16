"""Search for stored literals outside the nearest-neighbor pool."""

import pytest

from mempalace_code.reader import read_slice
from mempalace_code.searcher import _search_memories_in_store, code_search, search, search_memories
from mempalace_code.storage import open_store


@pytest.fixture
def distant(tmp_path, pin_cosine):
    path = str(tmp_path / "palace")
    store = open_store(path, create=True)
    target = "parcel_route_conflict"
    pin_cosine(target, 1, 1)
    near = [pin_cosine(f"{target}_suffix {i}", 0.9, 2) for i in range(55)]
    denied = [pin_cosine(f"{target} {i}", 0.99, 3) for i in range(12)]
    deep = pin_cosine(("orbit " * 400) + "\n" + target, -0.2, 4)
    meta = {"wing": "dev", "room": "lib", "language": "python", "source_file": "src/x.py"}
    store.add(
        ids=[f"near{i}" for i in range(len(near))]
        + [f"denied{i}" for i in range(len(denied))]
        + ["deep"],
        documents=near + denied + [deep],
        metadatas=[{**meta, "source_file": "other.py"}] * len(near)
        + [{**meta, "wing": "other"}] * len(denied)
        + [{**meta, "line_start": 34, "line_end": 35}],
    )
    return path, target


def test_literal_beyond_first_fifty_and_compact_read(distant, capsys):
    path, query = distant
    store = open_store(path, create=False)
    # Low-level vector queries (including duplicate checks) retain cosine order.
    assert "deep" not in store.query([query], n_results=50, where={"wing": "dev"})["ids"][0]
    hits = search_memories(query, path, wing="dev", n_results=50)["results"]
    assert len({h["id"] for h in hits}) == len(hits) == 50
    assert hits[0]["id"] == "deep"
    assert hits[0]["literal_match"] == {"field": "text", "exact_case": True, "line": 35}
    assert hits[0]["similarity"] == -0.2
    assert all("literal_match" not in h for h in hits[1:])
    search(query, path, wing="dev", compact=True, n_results=1)
    out = capsys.readouterr().out
    assert "line 35" in out
    assert "Lines:  34-35" in out
    assert "--start 34 --end 35 --wing dev" in out


@pytest.mark.parametrize("retained", [False, True])
def test_literal_scope_is_applied_before_candidate_limits(distant, retained):
    path, query = distant
    store = open_store(path, create=False, read_only=retained)

    def scoped(allowed, wing=None, room=None):
        if retained:
            return _search_memories_in_store(store, query, wing, room, 1, allowed_wings=allowed)
        return search_memories(query, path, wing, room, 1, allowed_wings=allowed)

    allowed = frozenset({"dev", "missing"})
    assert scoped(allowed)["literal_evidence"] == "match_returned"
    assert "literal_evidence" not in scoped(allowed, "other")
    assert scoped(allowed, room="absent")["literal_evidence"] == "not_checked"
    assert scoped(allowed)["results"][0]["id"] == "deep"
    assert scoped(allowed, "other")["error"] == "scope_denied"
    assert scoped(allowed, "missing")["results"] == []
    assert scoped(allowed, room="absent")["results"] == []
    assert scoped(frozenset())["results"] == []


@pytest.mark.parametrize("rerank", [None, "hybrid"])
def test_code_filters_and_scores(distant, rerank):
    path, query = distant
    hit = code_search(path, query, wing="dev", rerank=rerank, n_results=1)["results"][0]
    assert hit["id"] == "deep"
    assert hit["ranking"]["vector_distance"] == pytest.approx(2.4)
    filtered = code_search(path, query, wing="dev", file_glob="other.py", n_results=1)
    assert filtered["literal_evidence"] == "no_match_returned"
    assert code_search(path, query, file_glob="absent.py")["literal_evidence"] == "not_checked"
    assert "literal_match" not in filtered["results"][0]


def test_semantic_answer_without_literal_even_at_full_token_overlap(tmp_path, pin_cosine):
    path = str(tmp_path / "palace")
    query = pin_cosine("retry-budget", 1, 1)
    answer = pin_cosine("The retry budget is four attempts.", 0.8, 2)
    open_store(path).add(ids=["policy"], documents=[answer], metadatas=[{"wing": "dev"}])

    plain = search_memories(query, path)["results"][0]
    hybrid = code_search(path, query, rerank="hybrid")["results"][0]
    assert hybrid["ranking"]["hybrid_score"] == 1
    for hit in (plain, hybrid):
        assert hit["text"] == answer
        assert hit["similarity"] == 0.8
        assert "literal_match" not in hit


def test_deleted_definition_and_near_name_after_refresh(tmp_path):
    from mempalace_code.miner import mine

    root = tmp_path / "project"
    root.mkdir()
    (root / "mempalace.yaml").write_text("wing: dev\nrooms: [general]\n")
    path = str(tmp_path / "palace")
    old = root / "old.py"
    old.write_text("class InvoiceTaxResolverV2:\n    pass\n")
    new = root / "new.py"
    new.write_text("class InvoiceTaxResolverV3:\n    pass\n")
    mine(str(root), path, skip_optimize=True)

    def hits(query):
        return search_memories(query, path, wing="dev")["results"]

    assert hits("InvoiceTaxResolverV3")[0]["literal_match"]["exact_case"]
    before = search_memories("InvoiceTaxResolverV3", path, wing="dev")
    new.unlink()
    assert search_memories("InvoiceTaxResolverV3", path, wing="dev") == before
    assert before["literal_evidence"] == "match_returned"
    mine(str(root), path, skip_optimize=True)
    refreshed = search_memories("InvoiceTaxResolverV3", path, wing="dev")
    assert refreshed["literal_evidence"] == "no_match_returned"
    assert refreshed["results"]
    for hit in hits("InvoiceTaxResolverV3"):
        assert hit["source_file"] == str(old.resolve())
        assert "literal_match" not in hit
    assert hits("InvoiceTaxResolverV2")[0]["literal_match"]["exact_case"]


@pytest.mark.parametrize(
    ("query", "field", "value"),
    [
        ("can't open: job 30", "text", "can't open: job 30"),
        ("loader.queue-79", "text", "loader.queue-79"),
        ("Ключ_東京", "text", "ключ_東京"),
        ("foo[7]+%_x", "text", "foo[7]+%_x"),
        ("SplitBuffer", "symbol_name", "SplitBuffer"),
        ("settings.toml", "source_file", "/src/settings.toml"),
        ("docs/api.md", "source_file", "/repo/docs/api.md"),
    ],
)
def test_literal_fields_and_escaping(tmp_path, pin_cosine, query, field, value):
    path = str(tmp_path / "palace")
    pin_cosine(query, 1, 1)
    store = open_store(path, create=True)
    store.add(
        ids=["near", "far"],
        documents=[
            pin_cosine("other", 0.9, 2),
            pin_cosine(f"'{value}'" if field == "text" else "body", 0.1, 3),
        ],
        metadatas=[{"wing": "w"}, {"wing": "w", **({field: value} if field != "text" else {})}],
    )
    response = search_memories(query, path, n_results=1)
    assert response["literal_evidence"] == "match_returned"
    hit = response["results"][0]
    assert hit["id"] == "far"
    assert hit["literal_match"] == {"field": field, "exact_case": query in value}


def test_exact_case_survives_many_closer_variants(tmp_path, pin_cosine):
    path = str(tmp_path / "palace")
    store = open_store(path, create=True)
    query = pin_cosine("Job_ID", 1, 1)
    variants = [pin_cosine(f"job_id = {i}", 0.9, 2) for i in range(12)]
    store.add(
        ids=[str(i) for i in range(12)] + ["exact"],
        documents=variants + [pin_cosine("def Job_ID(): pass", 0.2, 3)],
        metadatas=[{"wing": "w"}] * 12
        + [{"wing": "w", "symbol_name": query, "line_start": 7, "line_end": 7}],
    )
    hit = search_memories(query, path, n_results=1)["results"][0]
    assert hit["id"] == "exact"
    assert hit["literal_match"] == {"field": "symbol_name", "exact_case": True, "line": 7}


@pytest.mark.parametrize(
    "query",
    [
        "where are the parcel routes chosen",
        "how to route?",
        "how to deploy",
        "data model",
        "invalid shard count",
        "explain parcel_route_conflict",
        "open src/file.py",
        "where is QueueWorker?",
        "orbit",
        "Model",
        "x",
        "42",
        "deploy?",
        "data.",
        "foo_bar\tbad",
        'foo"bar_baz',
        '"foo_bar" extra',
        '""',
        '"!!!"',
        "why: is this paused?",
        '"unfinished',
        'unfinished"',
        "a" * 257,
        "x\ny",
        "!!!",
    ],
)
def test_semantic_route_avoids_literal_scan(distant, monkeypatch, query):
    path, _ = distant
    store = open_store(path, create=False)

    def unexpected(*args, **kwargs):
        pytest.fail("semantic-only search scanned for literals")

    monkeypatch.setattr(store, "_literal_candidates", unexpected)
    where = {"wing": "dev"}
    semantic = store.query([query], n_results=3, where=where)
    assert store.query([query], n_results=3, where=where, literal_recall=True) == semantic


def test_reuse_saturated_prefix_and_scan_for_second_source(tmp_path, pin_cosine, monkeypatch):
    path = str(tmp_path / "palace")
    store = open_store(path)
    query = pin_cosine("motion_stop", 1, 1)
    store.add(
        ids=["first", "copy", "second", "unrelated"],
        documents=[
            pin_cosine("motion_stop 1", 0.9, 2),
            pin_cosine("motion_stop 2", 0.8, 3),
            pin_cosine("motion_stop 3", 0.3, 4),
            pin_cosine("unrelated", 0.5, 5),
        ],
        metadatas=[{"wing": "w", "source_file": f} for f in ("a", "a", "b", "c")],
    )
    scans = []
    native = store._literal_candidates

    def record(*args, metadata_only):
        scans.append(metadata_only)
        return native(*args, metadata_only=metadata_only)

    monkeypatch.setattr(store, "_literal_candidates", record)

    def hits(n):
        response = _search_memories_in_store(store, query, "w", None, n)
        assert response["literal_evidence"] == "match_returned"
        return response["results"]

    assert hits(1)[0]["literal_match"]["exact_case"]
    assert [h["id"] for h in hits(4)[:2]] == ["first", "second"]
    assert scans == [True, True]
    assert [h["id"] for h in hits(2)] == ["first", "second"]
    assert scans == [True, True, False]


def test_text_matches_do_not_displace_a_distant_definition(tmp_path, pin_cosine):
    path = str(tmp_path / "palace")
    query = pin_cosine("QueueWorker", 1, 1)
    store = open_store(path)
    store.add(
        ids=["first", "second", "third", "definition"],
        documents=[pin_cosine(f"caller{i}(QueueWorker())", 0.9, 2) for i in range(3)]
        + [pin_cosine("class QueueWorker: pass", 0.3, 3)],
        metadatas=[{"wing": "w", "source_file": str(i)} for i in range(3)]
        + [{"wing": "w", "source_file": "queue.py", "symbol_name": query}],
    )
    hits = _search_memories_in_store(store, query, "w", None, 3)["results"]
    assert hits[0]["id"] == "definition"
    assert hits[0]["literal_match"]["field"] == "symbol_name"
    assert len({h["id"] for h in hits}) == 3


@pytest.mark.parametrize(
    ("query", "stored"),
    [
        ('"could not find the input file"', "could not find the input file"),
        ("input: could not find the file", "input: could not find the file"),
        ('"invalid shard count"', "invalid shard count"),
        ('"orbit"', "orbit"),
        ('"data model"', "data model"),
    ],
)
def test_long_quoted_phrase_or_diagnostic(tmp_path, pin_cosine, query, stored):
    path = str(tmp_path / "palace")
    pin_cosine(query, 1, 1)
    store = open_store(path)
    store.add(
        ids=["near", "far"],
        documents=[pin_cosine("other", 0.9, 2), pin_cosine("log: " + stored, 0.1, 3)],
        metadatas=[{"wing": "w"}] * 2,
    )
    response = search_memories(query, path, n_results=1)
    assert response["literal_evidence"] == "match_returned"
    hit = response["results"][0]
    assert hit["id"] == "far"
    assert hit["literal_match"] == {"field": "text", "exact_case": True}


@pytest.mark.parametrize(("count", "limit"), [(1, 1), (12, 1), (12, 2), (12, 3)])
@pytest.mark.parametrize("name", ["QueueWorker", "queueworker"])
def test_symbol_continuations_do_not_hide_the_declaration(tmp_path, pin_cosine, count, limit, name):
    store = open_store(str(tmp_path / "palace"))
    query = pin_cosine("QueueWorker", 1, 1)
    meta = {"wing": "dev", "source_file": "queue.py", "symbol_name": name}
    declaration = pin_cosine(f"class {name}:", 0.1, 2)
    store.add(
        ids=["definition", "denied"] + [str(i) for i in range(count)],
        documents=[declaration, pin_cosine("class QueueWorker: pass", 0.99, 3)]
        + [pin_cosine(f"    value = {i}", 0.9, 4) for i in range(count)],
        metadatas=[
            {**meta, "line_start": 7, "line_end": 7},
            {**meta, "wing": "other", "line_start": 1, "line_end": 1},
        ]
        + [{**meta, "line_start": i + 8, "line_end": i + 8} for i in range(count)],
    )
    hits = _search_memories_in_store(store, query, "dev", None, limit)["results"]
    assert hits[0]["id"] == "definition"
    assert hits[0]["literal_match"] == {
        "field": "symbol_name",
        "exact_case": name == query,
        "line": 7,
    }
    line = hits[0]["literal_match"]["line"]
    result = read_slice(store, hits[0]["source_file"], line, line, wing="dev")
    assert result["lines"][0]["text"] == declaration


@pytest.mark.parametrize("limit", [1, 2, 3])
@pytest.mark.parametrize("recursive_calls", [1, 32])
def test_recursive_call_does_not_hide_declaration(tmp_path, pin_cosine, limit, recursive_calls):
    store = open_store(str(tmp_path / "palace"))
    query = pin_cosine("process_queue", 1, 1)
    meta = {"wing": "dev", "source_file": "queue.py", "symbol_name": query}
    declaration = pin_cosine("def process_queue(job):", 0.1, 2)
    count = max(12, recursive_calls)
    body = [
        pin_cosine(
            "    return process_queue(next_job)" if i < recursive_calls else f"    step = {i}",
            0.95 if i == 0 else 0.9,
            3,
        )
        for i in range(count)
    ]
    store.add(
        ids=[str(i) for i in range(count)] + ["definition", "denied"],
        documents=body + [declaration, pin_cosine("def process_queue(x): pass", 0.99, 4)],
        metadatas=[{**meta, "line_start": i + 50, "line_end": i + 50} for i in range(count)]
        + [
            {**meta, "line_start": 7, "line_end": 7},
            {**meta, "wing": "other", "line_start": 1, "line_end": 1},
        ],
    )
    hits = _search_memories_in_store(store, query, "dev", None, limit)["results"]
    assert len({hit["id"] for hit in hits}) == limit
    assert hits[0]["id"] == "definition"
    assert hits[0]["literal_match"] == {"field": "symbol_name", "exact_case": True, "line": 7}
    assert hits[0]["similarity"] == 0.1
    assert read_slice(store, "queue.py", 7, 7, wing="dev")["lines"][0]["text"] == declaration


@pytest.mark.parametrize("limit", [1, 2, 3])
@pytest.mark.parametrize("references", [1, 12])
def test_declaration_in_later_chunk_beats_earlier_reference(
    tmp_path, pin_cosine, limit, references
):
    store = open_store(str(tmp_path / "palace"))
    query = pin_cosine("run_task", 1, 1)
    meta = {"wing": "dev", "source_file": "jobs", "symbol_name": query, "language": "python"}
    store.add(
        ids=[str(i) for i in range(references)] + ["definition"],
        documents=[pin_cosine(f"# See run_task {i}", 0.9, 2) for i in range(references)]
        + [pin_cosine("# run_task entry point\nasync def run_task():", 0.1, 3)],
        metadatas=[{**meta, "line_start": i + 1, "line_end": i + 1} for i in range(references)]
        + [{**meta, "line_start": 20, "line_end": 21}],
    )
    hit = _search_memories_in_store(store, query, "dev", None, limit)["results"][0]
    assert hit["id"] == "definition"
    assert hit["literal_match"]["line"] == 21


def test_writable_store_query_does_not_cap_later_writes(distant):
    path, query = distant
    store = open_store(path, create=False)
    assert store._embedder is None
    store.query([query], literal_recall=True)
    store.add(ids=["after"], documents=["later write"], metadatas=[{"wing": "dev"}])
    store.upsert(ids=["after"], documents=["updated"], metadatas=[{"wing": "dev"}])
    assert not store._search_embedder


@pytest.mark.parametrize(
    "query,expected",
    [
        ("parcel_route", "no_match_returned"),
        ("parcel_manifest", "no_match_returned"),
        ('"manifest ready"', "no_match_returned"),
        ("explain parcel_route", "not_checked"),
        ("parcel_route or parcel_manifest", "not_checked"),
        ("parcel_route_v2", "match_returned"),
    ],
)
def test_literal_evidence_in_scope(tmp_path, query, expected):
    path = str(tmp_path / "palace")
    open_store(path).add(
        ids=["old", "next", "excluded"],
        documents=[
            "parcel_route_v2 manifest",
            "ready",
            "parcel_route parcel_manifest manifest ready",
        ],
        metadatas=[{"wing": "dev", "room": room} for room in ("lib", "lib", "tests")],
    )
    result = search_memories(query, path, wing="dev", room="lib")
    assert len(result["results"]) == 2
    assert result["literal_evidence"] == expected
    assert any("literal_match" in h for h in result["results"]) == (expected == "match_returned")


def test_literal_evidence_empty_and_unavailable(tmp_path, monkeypatch):
    path = str(tmp_path / "palace")
    store = open_store(path)
    assert (
        _search_memories_in_store(store, "route_id", None, None, 1)["literal_evidence"]
        == "not_checked"
    )

    def unavailable(**kwargs):
        return {
            "ids": [["id"]],
            "documents": [["route_id"]],
            "metadatas": [[{}]],
            "distances": [[0]],
        }

    monkeypatch.setattr(store, "query", unavailable)
    result = _search_memories_in_store(store, "route_id", None, None, 1)
    assert result["literal_evidence"] == "not_checked"

    def broken(**kwargs):
        raise RuntimeError("read failed")

    monkeypatch.setattr(store, "query", broken)
    result = _search_memories_in_store(store, "route_id", None, None, 1)
    assert "error" in result
    assert "literal_evidence" not in result


def test_code_evidence_excludes_discarded_matches(tmp_path, monkeypatch):
    path = str(tmp_path / "palace")
    store = open_store(path)
    store.add(
        ids=["a", "b"],
        documents=["route_id", "other"],
        metadatas=[{"source_file": "a.py"}, {"source_file": "b.py"}],
    )
    native = store.query

    def ignore_filter(**kwargs):
        kwargs.pop("where")
        return native(**kwargs)

    monkeypatch.setattr(store, "query", ignore_filter)
    result = code_search(path, "route_id", file_glob="b.py", _read_store=lambda: store)
    assert [hit["id"] for hit in result["results"]] == ["b"]
    assert result["literal_evidence"] == "no_match_returned"

    # The metadata prefilter can go stale before the final path check.
    monkeypatch.setattr(store, "count_by", lambda column: {"gone.py": 1})
    result = code_search(path, "route_id", file_glob="gone.py", _read_store=lambda: store)
    assert result["results"] == []
    assert result["literal_evidence"] == "no_match_returned"


def test_nested_scans_are_isolated_on_error():
    from mempalace_code.retrieval_rerank import LiteralScan, literal_patterns, promote_literals

    outer, inner = LiteralScan(), LiteralScan()

    def failed_query():
        with inner.track():
            promote_literals([], [{"text": "other"}], literal_patterns("route_id"), 1)
            raise RuntimeError("failed")

    with outer.track():
        with pytest.raises(RuntimeError, match="failed"):
            failed_query()
        assert inner.evidence([]) == "no_match_returned"
        assert outer.evidence([]) == "not_checked"
        promote_literals([], [{"text": "other"}], literal_patterns("route_id"), 1)
        assert outer.evidence([]) == "no_match_returned"
