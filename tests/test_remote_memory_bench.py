"""Native macOS benchmark memory accounting, independent of the search runtime."""

import importlib.util
import mmap
import os
import sys
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "remote_memory_bench", Path(__file__).parents[1] / "benchmarks" / "remote_memory_bench.py"
)
assert _SPEC is not None
assert _SPEC.loader is not None
bench = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(bench)


def test_linux_memory_fields_unchanged(tmp_path, monkeypatch):
    process = tmp_path / "proc" / "1234"
    process.mkdir(parents=True)
    (process / "status").write_text("VmRSS: 1024 kB\nVmHWM: 2048 kB\nThreads: 3\n")
    (process / "maps").write_text("/lib/onnxruntime.so\n")
    (process / "smaps_rollup").write_text("0000-ffff [rollup]\nPss: 512 kB\nAnonymous: 256 kB\n")
    monkeypatch.setattr(bench.sys, "platform", "linux")
    monkeypatch.setattr(bench, "Path", lambda path: tmp_path / path.lstrip("/"))
    assert bench.memory(1234) == {
        "rss_kib": 1024,
        "peak_kib": 2048,
        "pss_kib": 512,
        "anonymous_kib": 256,
        "threads": 3,
        "embedding_native_loaded": True,
    }


@pytest.mark.skipif(sys.platform != "darwin", reason="requires real proc_pid_rusage")
def test_darwin_memory_native_sizes_and_failure():
    sample = bench.memory(os.getpid())
    assert sample["rss_kib"] > 0
    assert sample["phys_footprint_kib"] > 0
    assert sample["pss_kib"] is None
    assert sample["embedding_native_loaded"] is None
    with mmap.mmap(-1, 32 * 1024 * 1024) as allocation:
        for offset in range(0, len(allocation), mmap.PAGESIZE):
            allocation[offset] = 1
        allocated = bench.memory(os.getpid())
        assert allocated["rss_kib"] - sample["rss_kib"] >= 24 * 1024
        assert allocated["phys_footprint_kib"] - sample["phys_footprint_kib"] >= 24 * 1024
    with pytest.raises(ProcessLookupError):
        bench.memory(2**30)
