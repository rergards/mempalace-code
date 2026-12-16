"""Checks for benchmark truth, evidence, safety and cost accounting."""

import json
import shutil

import pytest

from benchmarks.source_eval.client import gather, read
from benchmarks.source_eval.fixture import ROOT, labels, verify
from benchmarks.source_eval.run import checked, cost
from benchmarks.source_eval.score import changes, score, summarize


def test_frozen_splits_and_regenerated_truth(tmp_path):
    sets = verify()
    dev, files, truth = sets["development"]
    assert files["jobs/balance.py"].count(dev["questions"][0][2]) == 2
    assert truth["incident"]["expected"]["jobs/balance.py"]["start"] == 32
    assert len(sets["holdout"][2]) == 19
    for name in sets:
        shutil.copytree(ROOT / name, tmp_path / name)
        (tmp_path / name / "labels.json").unlink()
    verify(tmp_path, freeze=True)
    assert (tmp_path / "manifest.json").read_bytes() == (ROOT / "manifest.json").read_bytes()
    with pytest.raises(FileExistsError):
        verify(tmp_path, freeze=True)
    (tmp_path / "holdout/labels.json").write_text("{}")
    with pytest.raises(ValueError, match="freeze mismatch"):
        verify(tmp_path)
    p = tmp_path / "holdout/cases.json"
    spec = json.loads(p.read_bytes())
    spec["questions"][1][3] = dev["questions"][0][2].upper()
    p.write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="overlapping"):
        verify(tmp_path)


def test_development_verifies_without_blind_files(tmp_path):
    shutil.copytree(ROOT / "development", tmp_path / "development")
    shutil.copyfile(ROOT / "manifest.json", tmp_path / "manifest.json")
    assert list(verify(tmp_path, development=True)) == ["development"]
    with pytest.raises(ValueError, match="both splits"):
        verify(tmp_path, development=True, freeze=True)
    (tmp_path / "development/labels.json").write_text("{}")
    with pytest.raises(ValueError, match="freeze mismatch"):
        verify(tmp_path, development=True)


def test_ambiguous_or_contaminated_literal():
    spec, files, _ = verify(development=True)["development"]
    with pytest.raises(ValueError, match="literal truth"):
        labels(spec, files | {"other.py": files["jobs/balance.py"]})
    with pytest.raises(ValueError, match="ambiguous"):
        labels(spec, files | {"notes/docks.md": files["notes/docks.md"] * 2})


def test_scope_stale_and_multifile(tmp_path):
    files = {"a": "first\nsecond\n", "b": "other\n"}
    for p, text in files.items():
        (tmp_path / p).write_text(text)
    a, b = [read(tmp_path, p, 1) for p in files]
    truth = {"expected": {"a": {"start": 2, "end": 2}, "b": {"start": 1, "end": 1}}}

    def rate(*hits):
        return score(hits, tmp_path, files, truth)

    assert rate(a, a)["source"] is None
    assert rate(a, b)["evidence"] == 2
    bad = rate(a | {"wing": "forbidden", "similarity": 0.8}, b)
    assert bad["wrong"]
    assert bad["leak"]
    assert bad["confident_miss"]
    assert rate(a | {"source_file": str(tmp_path / ".." / "a")}, b)["leak"]
    old = rate(a | {"text": "old"}, b)
    assert old["stale"]
    assert old["source"] == 2
    assert old["evidence"] is None
    clipped = rate(a | {"text": "first", "line_range": {"start": 1, "end": 1}}, b)
    assert clipped["source"] == 2
    assert clipped["evidence"] is None
    assert not clipped["stale"]
    no_answer = score([], tmp_path, files, {"expected": {}})
    stats = summarize([no_answer, rate(a, b), old])
    assert stats["evidence@1"] == 0
    assert stats["evidence@3"] == 0.5
    assert stats["evidence_mrr"] == 0.25
    assert stats["stale"] == 1 / 3
    assert summarize([no_answer])["source@1"] is None
    diff = changes({"x": old, "y": rate(a, b)}, {"x": rate(a, b), "y": old})
    assert diff["evidence@3"] == dict(lost=["y"], gained=["x"])
    with pytest.raises(ValueError, match="incomplete"):
        changes({"x": old}, {})


def test_client_retry_and_targeted_window(tmp_path):
    spec, files, truth = verify(development=True)["development"]
    path = tmp_path / "jobs/balance.py"
    path.parent.mkdir()
    path.write_text(files["jobs/balance.py"])
    _, _, q, retry, _ = spec["questions"][0]
    calls = []

    def empty(args):
        calls.append(args)
        return args, '{"results":[]}', []

    trace, _, packet = gather("skill", tmp_path, q, retry, empty)
    assert len(trace) == 2
    assert not packet
    assert [request["query"] for request in calls] == [q, retry]
    assert {request["wing"] for request in calls} == {tmp_path.name}
    trace, _, packet = gather("targeted", tmp_path, q, retry, empty)
    assert len(trace) == 2
    assert len(packet[0]["text"].splitlines()) <= 11
    assert score(packet, tmp_path, files, truth["incident"])["evidence"] == 1
    assert checked({"results": []}) == []
    with pytest.raises(RuntimeError):
        checked({"error": "unavailable", "results": []})


def test_count_messages_without_truncating():
    from tokenizers import Tokenizer, models, pre_tokenizers

    tokenizer = Tokenizer(models.WordLevel({"да": 0}))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    assert cost(tokenizer, ["да " * 600, "да"]) == dict(bytes=3004, tokens=601)


def test_reference_comparison_rejects_mismatched_instrument():
    from benchmarks.source_eval.compare import compare

    with pytest.raises(ValueError, match="unmatched manifest"):
        compare({"meta": {"manifest": "old"}}, {"meta": {"manifest": "new"}})


def test_diagnose_missing_index_without_swallowing_failures(monkeypatch, tmp_path):
    import subprocess

    from benchmarks.source_eval.run import stored

    result = subprocess.CompletedProcess([], 1, "", "  Not found: no palace chunks for 'x'")
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: result)
    truth = {"wing": "sample", "expected": {"x": {"start": 1, "end": 2}}}
    assert stored(tmp_path, truth, {"x": "text"}) == {"x": "unindexed"}
    result.stderr = "Read error: unavailable"
    with pytest.raises(RuntimeError, match="unexpected CLI exit"):
        stored(tmp_path, truth, {"x": "text"})


@pytest.mark.parametrize(
    "defect", ["ordinary", "noise", "duplicate", "text", "range", "chunk", "wing"]
)
def test_partial_mine_invalidates_run(tmp_path, monkeypatch, defect):
    from benchmarks.source_eval import run

    spec = dict(wing="local", other="away", before={}, foreign={"exact.md": "same\n"})
    files = {"ordinary.md": "one\ntwo\n", "noise.md": "one\n"}
    drawers = [
        dict(
            type="drawer",
            wing=wing,
            source_file=str(tmp_path / wing / path),
            chunk_index=0,
            line_start=1,
            line_end=len(text.splitlines()),
            text=text.rstrip("\n"),
        )
        for wing, sources in [("local", files), ("away", spec["foreign"])]
        for path, text in sources.items()
    ]
    if defect in ("ordinary", "noise"):
        drawers.pop(int(defect == "noise"))
    elif defect == "duplicate":
        drawers.append(drawers[0])
    else:
        drawers[0].update(
            dict(
                text=dict(text="one"),
                range=dict(line_end=1),
                chunk=dict(chunk_index=1),
                wing=dict(wing="away"),
            )[defect]
        )

    def fake_cli(work, command, *args, **kwargs):
        return {
            "mine": "",
            "read": "     1: same",
            "search": '{"error":"unknown_wing"}',
            "export": "\n".join(map(json.dumps, [{"type": "export_header"}, *drawers])),
        }[command], 1

    monkeypatch.setattr(run, "cli", fake_cli)
    with pytest.raises(RuntimeError, match="inventory"):
        run.prepare(tmp_path, {"sample": (spec, files, {})})


def reference():
    return json.loads((ROOT / "baseline.json").read_bytes())


def test_compare_rank_loss_inside_cutoff():
    from benchmarks.source_eval.compare import compare

    before, after = reference(), reference()
    after["rows"]["mcp"]["both"].update(source=3, evidence=3)
    delta = compare(before, after)["mcp"]
    for measure in ("source", "evidence"):
        assert not delta[f"{measure}@3"]["lost"]
        assert delta[f"{measure}_rank"]["lost"] == {"both": [2, 3]}
        assert delta[f"{measure}_mrr"]["lost"]["multi"] == pytest.approx([0.5, 5 / 12])
        assert "all" in delta[f"{measure}_mrr"]["lost"]
        assert compare(after, before)["mcp"][f"{measure}_rank"]["gained"] == {"both": [3, 2]}


@pytest.fixture
def retry_report(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from benchmarks.source_eval import run

    sets = verify(development=True)
    retry = sets["development"][0]["questions"][0][3]
    calls = []

    class MockSession:
        def __init__(self, *args):
            self.catalog = {"tools": ["search"]}
            self.process = SimpleNamespace(pid=42)

        def query(self, args):
            calls.append(args)
            hits = []
            if args["query"] == retry or args.get("limit") == 50:
                hits.append(dict(wing="away", text="distractor"))
            return {"name": "search", "arguments": args}, json.dumps({"results": hits}), hits

        def call(self, *args):
            return {"result": {"isError": True, "content": [{"text": '{"error":"unknown_wing"}'}]}}

    monkeypatch.setattr(run, "TraceSession", MockSession)
    monkeypatch.setattr(run, "cli", lambda *a, **kw: ('{"results":[]}', 1))
    monkeypatch.setattr(run, "memory", lambda pid: {"peak_kib": 0})
    monkeypatch.setattr(run, "cost", lambda *a, **kw: dict(bytes=0, tokens=0))
    report = run.evaluate(tmp_path, sets, reference()["meta"], None, "mempalace_search")
    return report, calls


def test_limit_50_both_surfaces(retry_report):
    report, calls = retry_report
    assert [a["limit"] for a in calls if a.get("limit") == 50] == [50]
    incident = report["diagnostics"]["incident"]
    assert incident["mcp"]["top50"] == 1
    assert incident["mcp"]["leak"]
    assert incident["cli"]["top50"] == 0


def test_retry_leak_on_already_failed_task_is_loss(retry_report):
    from copy import deepcopy

    from benchmarks.source_eval.compare import compare

    after, _ = retry_report
    assert after["clients"]["skill"]["incident"]["unsafe"]
    assert not after["rows"]["mcp"]["incident"]["leak"]
    before = deepcopy(after)
    del before["clients"]
    before["totals"]["skill"]["unsafe"] = []
    delta = compare(before, after)
    assert delta["skill"]["lost"] == ["incident"]
    assert delta["skill"]["unsafe"]["added"] == ["incident"]
    assert not delta["catalog"]["lost"]
    assert compare(after, before)["skill"]["unsafe"]["resolved"] == ["incident"]


def test_cost_independent_of_work_path(tmp_path):
    import hashlib

    from tokenizers import Tokenizer, models, pre_tokenizers

    tokenizer = Tokenizer(models.WordLevel({"unknown": 0}, unk_token="unknown"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()

    def messages(work):
        path = str(work / "wing/file.py")
        suffix = hashlib.md5((path + "0").encode(), usedforsecurity=False).hexdigest()[:16]
        hit = dict(source_file=path, id="drawer_wing_general_" + suffix)
        return [json.dumps(dict(results=[hit])), dict(source_file=path)]

    short = tmp_path / "a"
    long = tmp_path / "long directory" / "elsewhere"
    assert cost(tokenizer, messages(short), short) == cost(tokenizer, messages(long), long)

    from pathlib import Path

    from benchmarks.source_eval.run import normalized

    assert normalized(messages(long)[0], long) == messages(Path("/fixture"))[0]


def test_provenance_format_and_frozen_instrument():
    import hashlib

    from benchmarks.source_eval.compare import compare
    from benchmarks.source_eval.run import sha256_ref

    baseline = reference()
    meta = baseline["meta"]
    assert meta["manifest"] == json.loads((ROOT / "manifest.json").read_bytes())
    assert sha256_ref(b"sample") == "sha256:" + hashlib.sha256(b"sample").hexdigest()
    assert meta["harness"] == {f.name: sha256_ref(f.read_bytes()) for f in ROOT.glob("*.py")}
    assert meta["transport"] == sha256_ref((ROOT.parent / "remote_memory_bench.py").read_bytes())
    for name in ("tokenizer", "onnx", "transport", "skill", "lock"):
        algorithm, digest = meta[name].split(":")
        assert algorithm == "sha256"
        assert len(bytes.fromhex(digest)) == 32
    for run in baseline["replicates"].values():
        if run["wheel"] is not None:
            assert run["wheel"].startswith("sha256:")
    other = reference()
    compare(baseline, other)
    other["meta"]["tokenizer"] = meta["tokenizer"].removeprefix("sha256:")
    with pytest.raises(ValueError, match="unmatched tokenizer"):
        compare(baseline, other)


def test_development_reference_requires_matching_instrument_and_split():
    from benchmarks.source_eval.compare import compare

    baseline = reference()
    candidate = reference()["development"]
    candidate["meta"] = baseline["meta"] | dict(development=True, inventory=candidate["inventory"])
    _, _, truth = verify(development=True)["development"]
    assert candidate["groups"] == {key: row["slice"] for key, row in truth.items()}
    assert not compare(baseline, candidate)["cli"]["evidence_rank"]["lost"]
    for key, value in (
        ("transport", "sha256:" + "0" * 64),
        ("inventory", {}),
        ("harness", {}),
        ("development", False),
    ):
        altered = candidate | {"meta": candidate["meta"] | {key: value}}
        mismatch = "inventory" if key == "development" else key
        with pytest.raises(ValueError, match=f"unmatched {mismatch}"):
            compare(baseline, altered)
    with pytest.raises(ValueError, match="unmatched question set"):
        compare(baseline, candidate | {"groups": {}})
