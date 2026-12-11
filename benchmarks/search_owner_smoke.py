"""Failure/recovery exercise against installed entrypoints and a disposable palace."""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from remote_memory_bench import Session
from search_owner_bench import start_owner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", required=True)
    parser.add_argument("--palace", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--socket-root", required=True, type=Path)
    args = parser.parse_args()
    report = {}
    with ExitStack() as stack:
        root = stack.enter_context(tempfile.TemporaryDirectory(prefix="mp-owner-smoke-"))
        socket_root = stack.enter_context(
            tempfile.TemporaryDirectory(prefix="mp-", dir=args.socket_root)
        )
        path = str(Path(socket_root) / "private" / "search.sock")
        process = start_owner(args.executable, args.palace, path, stack)
        session = Session(args.executable, args.palace, stack, path)
        _, original = session.search("semantic search")
        denied = session.call("tools/call", {"name": "mempalace_mine", "arguments": {}})
        assert "error" in denied, denied
        report["write_tool_refused"] = True
        process.kill()
        assert process.wait(timeout=30) != 0
        down = session.call(
            "tools/call", {"name": "mempalace_search", "arguments": {"query": "semantic search"}}
        )
        assert down["result"]["isError"], down
        payload = json.loads(down["result"]["content"][0]["text"])
        assert payload["error_code"] == "unavailable", payload
        assert payload["retryable"], payload
        report["kill_returns_retryable_unavailable"] = True
        process = start_owner(args.executable, args.palace, path, stack)
        assert session.search("semantic search")[1] == original
        report["same_attachment_recovers_after_restart"] = True
        # Exercise disconnect while a read is submitted, then prove the owner still answers.
        disposable = Session(args.executable, args.palace, stack, path)
        disposable.send(
            {
                "jsonrpc": "2.0",
                "id": 100,
                "method": "tools/call",
                "params": {
                    "name": "mempalace_search",
                    "arguments": {"query": "disconnect during query"},
                },
            }
        )
        disposable.send(
            {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 100}}
        )
        assert disposable.call("ping", {})["result"] == {}
        report["mcp_cancellation_keeps_attachment_responsive"] = True
        disposable.close()
        assert session.search("semantic search")[1] == original
        report["stdio_disconnect_owner_recovers"] = True
        os.chmod(path, 0o666)
        denied = session.call(
            "tools/call", {"name": "mempalace_search", "arguments": {"query": "semantic search"}}
        )
        assert denied["result"]["isError"], denied
        os.chmod(path, 0o600)
        report["unsafe_socket_refused_by_attachment"] = True

        assert session.search("semantic search")[1] == original
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(30)
            connection.connect(path)
            connection.sendall(
                (
                    json.dumps(
                        {
                            "id": "denied",
                            "deadline": time.monotonic() + 20,
                            "tool": "mempalace_mine",
                            "arguments": {},
                        }
                    )
                    + "\n"
                ).encode()
            )
            denied = json.loads(connection.recv(65536))
            assert denied["result"]["error_code"] == "invalid_request"
        report["raw_socket_write_tool_refused"] = True
        # Restart after a committed fixture write; runtime imports must come from the wheel.
        python = str(Path(args.executable).with_name("python"))
        mutation = subprocess.run(
            [
                python,
                "-c",
                "import sys; from mempalace_code.storage import open_store; s=open_store(sys.argv[1],create=False); s.add(ids=['restart-proof'],documents=['committed restart evidence'],metadatas=[{'wing':'public-docs','room':'general'}])",
                args.palace,
            ],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=180,
        )
        assert mutation.returncode == 0, mutation.stderr
        process.kill()
        process.wait(timeout=30)
        process = start_owner(args.executable, args.palace, path, stack)
        payload = session.search("committed restart evidence")[1]
        assert any(hit["id"] == "restart-proof" for hit in payload["results"])
        report["restart_reopens_committed_state"] = True
        missing = subprocess.run(
            [
                args.executable,
                "--search-server",
                str(Path(socket_root) / "missing" / "search.sock"),
                "--palace",
                args.palace,
            ],
            env={
                **os.environ,
                "HF_HOME": str(Path(root) / "empty-cache"),
                "HF_HUB_OFFLINE": "0",
                "TRANSFORMERS_OFFLINE": "0",
            },
            cwd=root,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert missing.returncode != 0, missing
        assert "fetch-model" in missing.stderr, missing
        assert not (Path(root) / "empty-cache").exists()
        report["missing_cache_refused_without_download_even_if_online_env"] = True
        forbidden = subprocess.run(
            [args.executable, "--search-owner", path, "--tools=mine"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert forbidden.returncode != 0
        report["attachment_non_search_profile_refused"] = True
        report["wrong_uid"] = "mocked unit test only; no other uid used"
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
