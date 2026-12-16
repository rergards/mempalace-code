"""Repository benchmarks must never select evaluation inputs as retrieval evidence."""

from pathlib import Path

import pytest

from benchmarks import code_retrieval_bench, dotnet_bench, embed_ab_bench, token_delta_bench


def test_default_repository_excludes_evaluation():
    root = Path(__file__).resolve().parents[2]
    evaluation = root / "benchmarks/source_eval"
    assert (evaluation / "holdout/cases.json").is_file()
    assert (evaluation / "holdout/labels.json").is_file()
    files = code_retrieval_bench.scan_corpus_files(root)
    assert root / "benchmarks/code_retrieval_bench.py" in files
    assert not any(p.is_relative_to(evaluation) for p in files)


@pytest.mark.parametrize(
    "scan",
    [
        code_retrieval_bench.scan_corpus_files,
        dotnet_bench.scan_corpus,
        embed_ab_bench.scan_corpus,
        token_delta_bench.scan_corpus,
    ],
)
def test_copied_repository_excludes_only_evaluation(tmp_path, scan):
    keep = tmp_path / "other/source_eval/control.py"
    keep.parent.mkdir(parents=True)
    keep.write_text("def control(): pass\n")
    excluded = tmp_path / "benchmarks/source_eval"
    for name in ["holdout/cases.json", "holdout/labels.json", "development/cases.json", "run.py"]:
        path = excluded / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}\n")
    assert scan(tmp_path) == [keep]


@pytest.mark.parametrize("rg", [None, "rg"])
def test_grep_exclusion_precedes_limit(tmp_path, monkeypatch, rg):
    from subprocess import CompletedProcess

    hidden = tmp_path / "benchmarks/source_eval/holdout/labels.json"
    visible = tmp_path / "other.py"
    monkeypatch.setattr(token_delta_bench, "_RG_PATH", rg)
    monkeypatch.setattr(
        token_delta_bench.subprocess,
        "run",
        lambda cmd, **kwargs: CompletedProcess(cmd, 0, f"{hidden}\n{visible}\n"),
    )
    assert token_delta_bench.grep_find_files("example", str(tmp_path), 1) == [str(visible)]
