"""Installed-wheel comparison of default processes with opt-in owner attachments.

Linux memory comes from /proc. No AI clients. Caller supplies a disposable palace,
HOME and explicitly fetched HF_HOME; launches run outside the source checkout.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import selectors
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

from remote_memory_bench import QUERIES, Session, memory


def start_owner(
    executable: str,
    palace: str,
    socket_path: str,
    stack: ExitStack,
    *,
    extra_args: tuple[str, ...] = (),
):
    stderr = stack.enter_context(tempfile.TemporaryFile(mode="w+"))  # noqa: SIM115
    process = subprocess.Popen(
        [executable, *extra_args, "--search-server", socket_path, "--palace", palace],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        cwd=tempfile.gettempdir(),
        text=True,
    )

    def close():
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=30)
        if process.stderr:
            process.stderr.close()

    stack.callback(close)
    selector = stack.enter_context(selectors.DefaultSelector())
    assert process.stderr is not None
    selector.register(process.stderr, selectors.EVENT_READ)
    deadline = time.monotonic() + 180
    while selector.select(max(0, deadline - time.monotonic())):
        assert process.stderr is not None
        line = process.stderr.readline()
        stderr.write(line)
        if "Search owner ready" in line:
            return process
        if not line:
            break
    stderr.seek(0)
    raise RuntimeError(f"owner startup failed: {stderr.read()}")


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, int(len(ordered) * fraction + 0.999999) - 1)]


def run(executable: str, palace: str, count: int, shared: bool, socket_root: Path) -> dict:
    with ExitStack() as stack, ThreadPoolExecutor(max_workers=count) as executor:
        root = stack.enter_context(tempfile.TemporaryDirectory(prefix="mp-", dir=socket_root))
        socket_path = str(Path(root) / "private" / "search.sock")
        owner = start_owner(executable, palace, socket_path, stack) if shared else None
        sessions = [
            Session(executable, palace, stack, socket_path if shared else None)
            for _ in range(count)
        ]

        def snapshot():
            return {
                "owner": memory(owner.pid) if owner else None,
                "attachments": [memory(session.process.pid) for session in sessions],
            }

        idle = snapshot()
        results = [[] for _ in sessions]
        latencies = [[] for _ in sessions]
        after_first = None
        for index, query in enumerate(QUERIES):
            replies = list(executor.map(lambda session, q=query: session.search(q), sessions))
            for position, (elapsed, payload) in enumerate(replies):
                latencies[position].append(elapsed)
                results[position].append(payload)
            if index == 0:
                after_first = snapshot()
        warm = [elapsed for session in latencies for elapsed in session[1:]]
        return {
            "mode": "owner" if shared else "per_process",
            "sessions": count,
            "idle": idle,
            "first": after_first,
            "twenty": snapshot(),
            "latencies_s": latencies,
            "warm_p50_s": statistics.median(warm),
            "warm_p95_s": percentile(warm, 0.95),
            "results_sha256": hashlib.sha256(
                json.dumps(results, sort_keys=True).encode()
            ).hexdigest(),
            "results": results,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", required=True)
    parser.add_argument("--palace", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--socket-root", required=True, type=Path)
    args = parser.parse_args()
    report = {"queries": QUERIES, "runs": [], "identical_results": False}
    for count in (1, 4, 8):
        candidate = run(args.executable, args.palace, count, True, args.socket_root)
        baseline = run(args.executable, args.palace, count, False, args.socket_root)
        assert baseline["results"] == candidate["results"], (
            f"search results differ at {count} sessions"
        )
        for result in (baseline, candidate):
            result.pop("results")
            report["runs"].append(result)
            print(
                json.dumps(
                    {key: result[key] for key in ("mode", "sessions", "warm_p50_s", "warm_p95_s")}
                ),
                flush=True,
            )
        report["identical_results"] = True
        Path(args.output).write_text(json.dumps(report, indent=2) + "\n")
    # Fixture metadata is public content; retain digests rather than local paths.
    report["fixture_sha256"] = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(Path(args.palace).parent.joinpath("fixture").glob("*.md"))
    }
    report["python"] = sys.version.split()[0]
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
