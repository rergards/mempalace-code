"""Measure installed search-only stdio processes without AI clients.

Run with the disposable environment's Python and an absolute --executable path.
The caller owns fixture creation, model fetching and cleanup. No palace writes occur.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import selectors
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

QUERIES = [
    "How does semantic search work?",
    "offline model setup and recovery",
    "backup and restore a palace",
    "search results and similarity scores",
    "mine project documentation",
    "read only search tools",
    "embedding model cache provenance",
    "FastEmbed CPU inference",
    "LanceDB storage crash safety",
    "filter results by wing and room",
    "install optional dependencies",
    "retrieve verbatim content",
    "incremental mining changed files",
    "file context and source lines",
    "recover a missing model cache",
    "CLI and MCP configuration",
    "search code symbols",
    "model dimensions and normalization",
    "automatic backups before optimize",
    "local first memory without external APIs",
]


def darwin_memory(pid: int) -> dict:
    import ctypes

    class RusageInfoV0(ctypes.Structure):
        _fields_ = [("uuid", ctypes.c_uint8 * 16)] + [
            (name, ctypes.c_uint64)
            for name in (
                "user_time",
                "system_time",
                "pkg_idle_wkups",
                "interrupt_wkups",
                "pageins",
                "wired_size",
                "resident_size",
                "phys_footprint",
                "proc_start_abstime",
                "proc_exit_abstime",
            )
        ]

    libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    libc.proc_pid_rusage.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    libc.proc_pid_rusage.restype = ctypes.c_int
    info = RusageInfoV0()
    # RUSAGE_INFO_V0, sys/resource.h: resident size and physical footprint are bytes.
    if libc.proc_pid_rusage(pid, 0, ctypes.byref(info)) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))
    return {
        "rss_kib": info.resident_size / 1024,
        "phys_footprint_kib": info.phys_footprint / 1024,
        "peak_kib": None,
        "pss_kib": None,
        "anonymous_kib": None,
        "threads": None,
        "embedding_native_loaded": None,
    }


def memory(pid: int) -> dict:
    if sys.platform == "darwin":
        return darwin_memory(pid)
    status = dict(
        line.split(":", 1) for line in Path(f"/proc/{pid}/status").read_text().splitlines()
    )
    maps = Path(f"/proc/{pid}/maps").read_text()
    rollup = dict(
        line.split(":", 1)
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines()[1:]
        if ":" in line
    )
    return {
        "rss_kib": int(status["VmRSS"].split()[0]),
        "peak_kib": int(status["VmHWM"].split()[0]),
        "pss_kib": int(rollup["Pss"].split()[0]),
        "anonymous_kib": int(rollup["Anonymous"].split()[0]),
        "threads": int(status["Threads"]),
        "embedding_native_loaded": any(name in maps for name in ("onnxruntime", "tokenizers")),
    }


class Session:
    def __init__(
        self,
        executable: str,
        palace: str,
        stack: ExitStack,
        owner: str | None = None,
        *,
        extra_args: tuple[str, ...] = (),
    ):
        self.stderr = stack.enter_context(tempfile.TemporaryFile(mode="w+"))  # noqa: SIM115
        self.process = subprocess.Popen(
            [
                executable,
                *extra_args,
                "--tools=search",
                *(["--search-owner", owner] if owner else []),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.stderr,
            text=True,
            bufsize=1,
            cwd=tempfile.gettempdir(),
            env={**os.environ, "MEMPALACE_PALACE_PATH": palace},
        )
        stack.callback(self.close)
        self.selector = stack.enter_context(selectors.DefaultSelector())
        assert self.process.stdout is not None
        self.selector.register(self.process.stdout, selectors.EVENT_READ)
        self.sequence = 0
        response = self.call(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "rss-benchmark", "version": "1"},
            },
        )
        assert "result" in response, response
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools = self.call("tools/list", {})
        assert [tool["name"] for tool in tools["result"]["tools"]] == ["mempalace_search"]

    def send(self, request: dict) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()

    def call(self, method: str, params: dict) -> dict:
        self.sequence += 1
        self.send({"jsonrpc": "2.0", "id": self.sequence, "method": method, "params": params})
        deadline = time.monotonic() + 180
        while self.selector.select(timeout=max(0, deadline - time.monotonic())):
            assert self.process.stdout is not None
            line = self.process.stdout.readline()
            if not line:
                break
            response = json.loads(line)
            if response.get("id") == self.sequence:
                return response
        self.stderr.seek(0)
        raise RuntimeError(f"stdio request failed: {self.stderr.read()}")

    def search(self, query: str) -> tuple[float, dict]:
        start = time.monotonic()
        response = self.call(
            "tools/call",
            {"name": "mempalace_search", "arguments": {"query": query, "limit": 5}},
        )
        elapsed = time.monotonic() - start
        assert "result" in response, response
        assert not response["result"].get("isError"), response
        content = response["result"]["content"]
        payload = json.loads(next(item["text"] for item in content if item["type"] == "text"))
        assert payload.get("results"), payload
        return elapsed, payload

    def close(self) -> None:
        if self.process.stdin:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=30)
        if self.process.stdout:
            self.process.stdout.close()


def run(executable: str, palace: str, count: int) -> dict:
    with ExitStack() as stack, ThreadPoolExecutor(max_workers=count) as executor:
        sessions = [Session(executable, palace, stack) for _ in range(count)]

        def snapshot() -> list[dict]:
            return [memory(session.process.pid) for session in sessions]

        idle = snapshot()
        assert not any(item["embedding_native_loaded"] for item in idle), idle
        latencies: list[list[float]] = [[] for _ in sessions]
        results: list[list[dict]] = [[] for _ in sessions]
        after_first = []
        for index, query in enumerate(QUERIES):
            replies = list(executor.map(lambda session, q=query: session.search(q), sessions))
            for position, (elapsed, payload) in enumerate(replies):
                latencies[position].append(elapsed)
                results[position].append(payload)
            if index == 0:
                after_first = snapshot()
        after_twenty = snapshot()
        # Preserve full payloads for exact ordered top-k/content/score comparisons.
        canonical = json.dumps(results, sort_keys=True).encode()
        return {
            "sessions": count,
            "idle": idle,
            "first": after_first,
            "twenty": after_twenty,
            "latencies_s": latencies,
            "results_sha256": hashlib.sha256(canonical).hexdigest(),
            "results": results,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", required=True)
    parser.add_argument("--palace", required=True)
    parser.add_argument("--sessions", type=int, nargs="+", default=[1, 4, 8])
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    report = {"queries": QUERIES, "runs": []}
    for count in args.sessions:
        result = run(args.executable, args.palace, count)
        report["runs"].append(result)
        Path(args.output).write_text(json.dumps(report, indent=2) + "\n")
        print(
            json.dumps({key: value for key, value in result.items() if key != "results"}),
            flush=True,
        )


if __name__ == "__main__":
    main()
