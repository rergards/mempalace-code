"""Installed-wheel bursts through independent real stdio attachments."""

from __future__ import annotations

import argparse
import json
import statistics
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

from remote_memory_bench import Session
from search_owner_bench import percentile, start_owner


def burst(executable: str, palace: str, path: str, count: int) -> dict:
    with ExitStack() as stack, ThreadPoolExecutor(max_workers=count) as executor:
        sessions = [Session(executable, palace, stack, path) for _ in range(count)]
        barrier = threading.Barrier(count)

        def search(session):
            barrier.wait(timeout=30)
            started = time.monotonic()
            response = session.call(
                "tools/call",
                {"name": "mempalace_search", "arguments": {"query": "semantic search", "limit": 5}},
            )
            elapsed = time.monotonic() - started
            assert "result" in response, response
            payload = json.loads(response["result"]["content"][0]["text"])
            if response["result"].get("isError"):
                assert payload["error_code"] == "unavailable", payload
                assert payload["retryable"] is True, payload
                return elapsed, False
            assert payload["results"], payload
            return elapsed, True

        replies = list(executor.map(search, sessions))
        served = [elapsed for elapsed, success in replies if success]
        unavailable = count - len(served)
        assert served
        if count <= 16:
            assert unavailable == 0, replies
            assert max(served) < 30, replies
        else:
            assert unavailable > 0, replies
        return {
            "attachments": count,
            "served": len(served),
            "unavailable": unavailable,
            "served_p50_s": statistics.median(served),
            "served_p95_s": percentile(served, 0.95),
            "latencies_s": [elapsed for elapsed, _ in replies],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", required=True)
    parser.add_argument("--palace", required=True)
    parser.add_argument("--socket-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with ExitStack() as stack:
        root = stack.enter_context(tempfile.TemporaryDirectory(prefix="mp-", dir=args.socket_root))
        path = str(Path(root) / "private" / "s")
        start_owner(args.executable, args.palace, path, stack)
        warmup = Session(args.executable, args.palace, stack, path)
        warmup.search("semantic search")
        warmup.close()
        report = {"transport": "real stdio attachments", "bursts": []}
        for count in (10, 16, 24):
            result = burst(args.executable, args.palace, path, count)
            report["bursts"].append(result)
            print(json.dumps(result), flush=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
