"""Offline protocol/lifecycle tests for the opt-in local search owner."""

import asyncio
import contextlib
import json
import os
import socket
import tempfile
import threading
import time
from pathlib import Path

import pytest

from mempalace_code import search_owner as owner


@pytest.fixture
def socket_path(monkeypatch):
    monkeypatch.setattr(owner, "check_ancestor", lambda info: None)
    with tempfile.TemporaryDirectory(prefix="mp-owner-") as root:
        yield Path(root) / "private" / "s"  # Stay within AF_UNIX limits under long temp roots.


def request(**changes):
    return {
        "id": "one",
        "tool": "mempalace_search",
        "deadline": time.monotonic() + 20,
        "arguments": {"query": "semantic search"},
        **changes,
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"tool": "mempalace_mine"},
        {"palace": "/other"},
        {"deadline": float("nan")},
        {"deadline": 10**500},
        {"deadline": True},
        {"deadline": time.monotonic() - 1},
        {"deadline": time.monotonic() + 3600},
        {"arguments": {"query": "x" * 10_001}},
        {"arguments": {"query": "x", "limit": True}},
        {"arguments": {"query": "x", "limit": 51}},
        {"arguments": {"query": "x", "limit": 2, "max_results": 3}},
        {"arguments": {"query": "\ud800"}},
        {"arguments": {"query": "x", "palace_path": "/other"}},
    ],
)
def test_owner_rejects_untrusted_requests(changes):
    with pytest.raises((ValueError, UnicodeError)):
        owner.validate_request(request(**changes))


def test_owner_schema_and_size():
    owner.validate_request(request())
    with pytest.raises(ValueError, match="size"):
        owner.encode({"large": "x" * owner.REQUEST_BYTES}, owner.REQUEST_BYTES)


def test_private_directory_and_socket_modes(socket_path):
    socket_path.parent.mkdir(mode=0o755)
    socket_path.parent.chmod(0o755)
    with pytest.raises(PermissionError):
        owner.private_path(socket_path.parent, 0o700, "directory")
    socket_path.parent.chmod(0o700)
    owner.private_path(socket_path.parent, 0o700, "directory")
    with socket.socket(socket.AF_UNIX) as connection:
        connection.bind(str(socket_path))
        socket_path.chmod(0o666)
        with pytest.raises(PermissionError):
            owner.private_path(socket_path, 0o600, "socket")
        socket_path.chmod(0o600)
        owner.private_path(socket_path, 0o600, "socket")
    linked = socket_path.parent / "link"
    linked.symlink_to(socket_path)
    with pytest.raises(PermissionError):
        owner.private_path(linked, 0o600, "socket")


def test_wrong_uid_refused(monkeypatch):
    left, right = socket.socketpair()
    with left, right:
        assert owner.peer_uid(left) == os.getuid()
        monkeypatch.setattr(owner, "peer_uid", lambda connection: os.getuid() + 1)
        with pytest.raises(PermissionError, match="uid"):
            owner.check_peer(right)


def test_mac_peer_credentials(monkeypatch):
    import struct

    class Peer:
        def getsockopt(self, level, option, size):
            assert (level, option, size) == (0, 1, 80)
            return struct.pack("=II", 0, os.getuid()) + bytes(72)

    monkeypatch.setattr(owner.sys, "platform", "darwin")
    assert owner.peer_uid(Peer()) == os.getuid()


async def running_server(path, search):
    ready = asyncio.Event()
    task = asyncio.create_task(owner.serve(path, search, ready=ready.set))
    await asyncio.wait_for(ready.wait(), 5)
    return task


async def stop(task):
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


def test_owner_roundtrip_restart_and_permissions(socket_path):
    async def scenario():
        task = await running_server(socket_path, lambda **kw: {"results": [kw]})
        try:
            result = await owner.forward(socket_path, {"query": "unchanged"})
            assert result == {"results": [{"query": "unchanged"}]}
            socket_path.chmod(0o666)
            assert (await owner.forward(socket_path, {"query": "x"}))["retryable"]
            socket_path.chmod(0o600)
            with pytest.raises(BlockingIOError):
                await owner.serve(socket_path, lambda **kw: {})
        finally:
            await stop(task)
        assert not socket_path.exists()
        assert (await owner.forward(socket_path, {"query": "x"}))["error_code"] == "unavailable"
        task = await running_server(socket_path, lambda **kw: {"results": ["reopened"]})
        try:
            assert (await owner.forward(socket_path, {"query": "x"}))["results"] == ["reopened"]
        finally:
            await stop(task)

    asyncio.run(scenario())


def test_queue_full_disconnect_and_no_overlapping_native_work(socket_path):
    entered = threading.Event()
    release = threading.Event()
    calls = []

    def search(**kw):
        calls.append(kw["query"])
        entered.set()
        assert release.wait(10)
        return {"results": [kw]}

    async def scenario():
        service = owner.SearchOwner(search, queue_size=1)
        worker = asyncio.create_task(service.worker())
        socket_path.parent.mkdir(mode=0o700)
        server = await asyncio.start_unix_server(service.handle, str(socket_path))
        socket_path.chmod(0o600)
        try:
            reader, writer = await asyncio.open_unix_connection(str(socket_path))
            writer.write(owner.encode(request(arguments={"query": "active"}), owner.REQUEST_BYTES))
            await writer.drain()
            assert await asyncio.to_thread(entered.wait, 5)
            # Occupy the sole waiting slot deterministically, then hit the actual socket.
            cancelled = asyncio.get_running_loop().create_future()
            service.enqueue(request(arguments={"query": "cancelled"}), cancelled)
            cancelled.cancel()
            admitted = asyncio.create_task(owner.forward(socket_path, {"query": "admitted"}))
            await asyncio.sleep(0.05)
            assert not admitted.done()
            writer.close()
            await writer.wait_closed()
            assert await asyncio.wait_for(reader.read(), 5) == b""
            release.set()
            assert (await asyncio.wait_for(admitted, 5))["results"]
            assert calls == ["active", "admitted"]
            assert (await owner.forward(socket_path, {"query": "after"}))["results"]
            assert calls == ["active", "admitted", "after"]
        finally:
            release.set()
            server.close()
            await server.wait_closed()
            await stop(worker)

    asyncio.run(scenario())


def test_deadline_skips_queued_work():
    async def scenario():
        calls = []
        service = owner.SearchOwner(lambda **kw: calls.append(kw) or {})
        future = asyncio.get_running_loop().create_future()
        service.enqueue(request(deadline=time.monotonic() - 1), future)
        worker = asyncio.create_task(service.worker())
        try:
            assert json.loads(await asyncio.wait_for(future, 5))["result"]["retryable"]
            assert calls == []
        finally:
            await stop(worker)

    asyncio.run(scenario())


def test_oversized_result_is_error(socket_path):
    async def scenario():
        task = await running_server(
            socket_path, lambda **kw: {"results": ["x" * owner.RESPONSE_BYTES]}
        )
        try:
            assert (await owner.forward(socket_path, {"query": "x"}))[
                "error_code"
            ] == "response_too_large"
        finally:
            await stop(task)

    asyncio.run(scenario())


def test_search_projection_identical_with_retained_read_only_handle(collection):
    from mempalace_code.searcher import _search_memories_in_store, search_memories
    from mempalace_code.storage import open_store

    store = collection
    store.add(
        ids=["one"],
        documents=["semantic search owner"],
        metadatas=[{"wing": "docs", "room": "intro"}],
    )
    retained = open_store(store._palace_path, create=False, read_only=True)
    assert _search_memories_in_store(retained, "search", None, None, 5) == search_memories(
        "search", store._palace_path
    )
    store.add(ids=["two"], documents=["committed later"], metadatas=[{"wing": "docs"}])
    assert _search_memories_in_store(retained, "later", None, None, 5) == search_memories(
        "later", store._palace_path
    )


def test_launcher_default_still_delegates(monkeypatch):
    from mempalace_code import mcp_launcher, mcp_server

    called = []
    monkeypatch.setattr(mcp_server, "main", lambda argv: called.append(argv))
    mcp_launcher.main(["--tools=search"])
    assert called == [["--tools=search"]]
