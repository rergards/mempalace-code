"""Counter and recovery checks independent of an installed embedding model."""

from types import SimpleNamespace

import pytest

from benchmarks.profile_workloads import Probe, fixture


def test_fixture_is_path_independent_and_refuses_reuse(tmp_path):
    left = tmp_path / "one"
    right = tmp_path / "two"
    assert fixture(left, "large") == fixture(right, "large")
    assert len(list(left.glob("*/tariffs.py"))) == 4
    assert (left / "atlas0/tariffs.py").read_bytes() != (left / "atlas1/tariffs.py").read_bytes()
    with pytest.raises(FileExistsError):
        fixture(left, "small")


def test_discarded_embedding_excludes_warmup_and_restores_function():
    def embed(_model, texts):
        return [[1]] * len(texts)

    target = SimpleNamespace(embed=embed)
    with Probe() as p:
        p.observe(target, "embed", "embed", "vectors")
        p.interrupt = "embed"
        target.embed(None, ["warmup"])
        with pytest.raises(KeyboardInterrupt):
            target.embed(None, ["foo", "bar"])
        assert p.data()["counts"] == dict(embed=2, vectors=3, warmup_vectors=1, discarded_vectors=2)
        p.reset()
        assert target.embed(None, ["x"]) == [[1]]
        assert p.data()["counts"] == dict(embed=1, vectors=1)
    assert target.embed is embed


def test_partial_scan_counts_uncommitted_chunks():
    miner = SimpleNamespace(prepare=lambda: ["a", "b"])
    with Probe() as p:
        p.observe(miner, "prepare", "prepare", "chunks")
        p.interrupt = "prepare"
        for _ in range(3):
            miner.prepare()
        with pytest.raises(KeyboardInterrupt):
            miner.prepare()
        assert p.data()["counts"] == dict(prepare=4, chunks=8, discarded_chunks=2)
        assert p.interrupt is None
