"""Verify offline refusal/retry and crash recovery on a disposable mined palace.

Use the same installed wheel and fixture as remote_memory_bench.py. The reference
is that benchmark's baseline JSON. Only the owned child process is killed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from contextlib import ExitStack
from pathlib import Path

from remote_memory_bench import QUERIES, Session, memory

from mempalace_code.storage import canonical_fastembed_cache_root


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", required=True)
    parser.add_argument("--palace", required=True)
    parser.add_argument("--hf-home", required=True)
    parser.add_argument("--reference", required=True)
    args = parser.parse_args()
    palace = Path(args.palace)

    def durable_bytes() -> dict:
        return {
            str(path.relative_to(palace)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in palace.rglob("*")
            if path.is_file()
            and (path.suffix in {".lance", ".manifest", ".sqlite3"} or "data" in path.parts)
        }

    before = durable_bytes()
    assert before
    expected = json.loads(Path(args.reference).read_text())["runs"][0]["results"][0][0]
    os.environ["HF_HOME"] = args.hf_home
    source_cache = canonical_fastembed_cache_root()
    with tempfile.TemporaryDirectory(prefix="mempalace-rss-recovery-") as scratch:
        os.environ.update(
            HF_HOME=str(Path(scratch) / "hf"), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1"
        )
        with ExitStack() as stack:
            session = Session(args.executable, args.palace, stack)
            assert not memory(session.process.pid)["embedding_native_loaded"]
            failed = session.call(
                "tools/call",
                {"name": "mempalace_search", "arguments": {"query": QUERIES[0]}},
            )
            assert "fetch-model" in json.dumps(failed), failed
            assert "results" not in json.loads(failed["result"]["content"][0]["text"])
            shutil.copytree(source_cache, canonical_fastembed_cache_root(), symlinks=True)
            _, payload = session.search(QUERIES[0])
            assert payload == expected
            invalid = session.call(
                "tools/call",
                {
                    "name": "mempalace_search",
                    "arguments": {"query": "offline", "wing": "absent-wing"},
                },
            )
            assert "error" in json.loads(invalid["result"]["content"][0]["text"])
            session.send(
                {
                    "jsonrpc": "2.0",
                    "id": 99,
                    "method": "tools/call",
                    "params": {"name": "mempalace_search", "arguments": {"query": QUERIES[1]}},
                }
            )
            session.process.kill()
            assert session.process.wait(timeout=30) == -9
        with ExitStack() as stack:
            session = Session(args.executable, args.palace, stack)
            _, payload = session.search(QUERIES[0])
            assert payload == expected
        health = subprocess.run(
            [
                str(Path(args.executable).with_name("mempalace-code")),
                "--palace",
                args.palace,
                "health",
                "--json",
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert health.returncode == 0, health.stdout + health.stderr
        assert durable_bytes() == before
    print(json.dumps({"offline_retry_and_crash_recovery": "pass", "unchanged_files": len(before)}))


if __name__ == "__main__":
    main()
