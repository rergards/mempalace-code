"""Regression cases from independent prototype review."""

import asyncio
import contextlib
import json
import os
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

from mempalace_code import search_owner as owner


def request(**changes):
    return {
        "id": "one",
        "tool": "mempalace_search",
        "deadline": time.monotonic() + 20,
        "arguments": {"query": "search"},
        **changes,
    }


async def stop(task):
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


@pytest.fixture
def socket_path(tmp_path_factory, monkeypatch):
    # Functional tests simulate trusted ancestors on sandbox mounts. Security
    # cases below exercise the real ancestor predicate without this substitution.
    if hasattr(owner, "check_ancestor"):
        monkeypatch.setattr(owner, "check_ancestor", lambda info: None)
    # Keep the full AF_UNIX path short even under a long isolated test root.
    return tmp_path_factory.mktemp("sock") / "private" / "s"


async def start(path, search):
    ready = asyncio.Event()
    task = asyncio.create_task(owner.serve(path, search, ready=ready.set))
    done, _ = await asyncio.wait(
        [task, asyncio.create_task(ready.wait())], timeout=5, return_when=asyncio.FIRST_COMPLETED
    )
    if task in done:
        await task
    assert ready.is_set()
    return task


def test_model_record_change_requires_restart(collection, monkeypatch):
    monkeypatch.setattr("mempalace_code.storage.preflight_embed_model", lambda model: None)
    from mempalace_code.searcher import _search_memories_in_store
    from mempalace_code.storage import _LANCE_TABLE, LanceStore, open_store

    collection.add(ids=["one"], documents=["search"], metadatas=[{}])
    # Simulate a legacy palace lacking model metadata.
    collection._require_table().replace_field_metadata("vector", {})
    retained = open_store(collection._palace_path, create=False, read_only=True)
    retained._ensure_embedder()
    retained._retained_embed_model = retained.embed_model
    before = _search_memories_in_store(retained, "search", None, None, 5)
    assert before["results"]
    writer = LanceStore(collection._palace_path, create=False, embed_model="other-same-dim")
    assert writer.record_embed_model() == "other-same-dim"
    assert (
        writer._require_db().open_table(_LANCE_TABLE).schema.field("vector").type.list_size == 384
    )
    for _ in range(2):
        after = _search_memories_in_store(retained, "search", None, None, 5)
        assert "results" not in after
        assert "restart" in after["error"].lower()
    # Filtered owner searches refresh taxonomy before running the search helper.
    service = owner.SearchOwner(lambda **kw: retained.count_by_pair("wing", "room"))
    result = json.loads(service.execute(request(arguments={"query": "x", "wing": "docs"})))[
        "result"
    ]
    assert result["error_code"] == "owner_restart_required"
    assert "restart" in result["error"].lower()
    assert not result["retryable"]


def test_invalid_owner_params_keep_id_and_unicode_bytes(socket_path):
    async def scenario():
        task = await start(socket_path, lambda **kw: {"results": [kw]})
        try:
            reader, writer = await asyncio.open_unix_connection(str(socket_path))
            writer.write(
                owner.encode(
                    request(arguments={"query": "x", "limit": 2, "max_results": 3}),
                    owner.REQUEST_BYTES,
                )
            )
            await writer.drain()
            response = await owner.read_message(reader, owner.RESPONSE_BYTES)
            writer.close()
            await writer.wait_closed()
            assert response["id"] == "one"
            assert response["result"]["error_code"] == "invalid_request"
            for size in (6000, 10000):
                query = "😀" * size
                assert (await owner.forward(socket_path, {"query": query}))["results"] == [
                    {"query": query}
                ]
            result = await owner.forward(socket_path, {"query": "😀" * 20000})
            assert result["error_code"] == "invalid_request"
            assert not result["retryable"]
        finally:
            await stop(task)

    asyncio.run(scenario())


def test_blank_direct_query_rejected():
    for query in ("", " \t\n"):
        with pytest.raises(ValueError, match="Blank"):
            owner.validate_request(request(arguments={"query": query}))


def test_live_socket_preserved(socket_path):
    async def scenario():
        socket_path.parent.mkdir(mode=0o700)
        server = await asyncio.start_unix_server(lambda r, w: w.close(), str(socket_path))
        socket_path.chmod(0o600)
        inode = socket_path.stat().st_ino
        try:
            with pytest.raises((OSError, RuntimeError), match="socket_in_use"):
                await asyncio.wait_for(owner.serve(socket_path, lambda **kw: {}), 2)
            assert socket_path.stat().st_ino == inode
        finally:
            server.close()
            await server.wait_closed()

    asyncio.run(scenario())


def test_shutdown_preserves_replacement_socket(socket_path):
    async def scenario():
        task = await start(socket_path, lambda **kw: {})
        socket_path.unlink()
        with socket.socket(socket.AF_UNIX) as replacement:
            replacement.bind(str(socket_path))
            inode = socket_path.stat().st_ino
            await stop(task)
            assert socket_path.stat().st_ino == inode

    asyncio.run(scenario())


def test_response_serialization_off_loop_and_capped(socket_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    original = owner.encode
    loop_thread = threading.get_ident()

    def slow(value, limit):
        if "results" in value or "results" in value.get("result", {}):
            assert threading.get_ident() != loop_thread
            entered.set()
            assert release.wait(5)
        return original(value, limit)

    async def scenario():
        task = await start(socket_path, lambda **kw: {"results": ["x" * (1024 * 1024)]})
        monkeypatch.setattr(owner, "encode", slow)
        search = asyncio.create_task(owner.forward(socket_path, {"query": "x"}))
        try:
            assert await asyncio.to_thread(entered.wait, 3)
            # This timer must fire while serialization is blocked, before release.
            tick = asyncio.Event()
            asyncio.get_running_loop().call_later(0.01, tick.set)
            await asyncio.wait_for(tick.wait(), 0.5)
            release.set()
            result = await asyncio.wait_for(search, 5)
            assert result["error_code"] == "response_too_large"
        finally:
            release.set()
            await stop(task)
            await asyncio.gather(search, return_exceptions=True)

    asyncio.run(scenario())


@contextlib.asynccontextmanager
async def stdio_attachment(monkeypatch, path):
    from types import SimpleNamespace

    incoming, outgoing = os.pipe()
    read_file = os.fdopen(incoming, "rb", buffering=0)
    write_file = os.fdopen(outgoing, "wb", buffering=0)
    replies = asyncio.Queue()

    class Output:
        @property
        def buffer(self):
            return self

        def write(self, data):
            replies.put_nowait(json.loads(data.decode("utf-8")))

        def flush(self):
            pass

    with monkeypatch.context() as patch:
        patch.setattr(owner.sys, "stdin", SimpleNamespace(buffer=read_file))
        patch.setattr(owner.sys, "stdout", Output())
        task = asyncio.create_task(owner.attach(path))

        async def send(data):
            await asyncio.to_thread(write_file.write, data)

        async def receive():
            return await asyncio.wait_for(replies.get(), 5)

        try:
            yield send, receive
        finally:
            await stop(task)
            write_file.close()
            read_file.close()


def tool_call(identifier, arguments):
    return {
        "jsonrpc": "2.0",
        "id": identifier,
        "method": "tools/call",
        "params": {"name": "mempalace_search", "arguments": arguments},
    }


def test_stdio_oversized_line_preserves_active_and_next_request(monkeypatch):
    async def scenario():
        entered, release = asyncio.Event(), asyncio.Event()

        async def forward(path, arguments):
            entered.set()
            await release.wait()
            return {"results": [arguments]}

        monkeypatch.setattr(owner, "forward", forward)
        async with stdio_attachment(monkeypatch, Path("unused")) as (send, receive):
            await send(owner.encode(tool_call(1, {"query": "active"}), owner.REQUEST_BYTES))
            await asyncio.wait_for(entered.wait(), 5)
            for _ in range(3):
                await send(b"x" * owner.REQUEST_BYTES)
            await send(b'\n{"jsonrpc":"2.0","id":2,"method":"ping"}\n')
            error, pong = await receive(), await receive()
            assert error["error"]["code"] == -32700
            assert pong == {"jsonrpc": "2.0", "id": 2, "result": {}}
            release.set()
            accepted = await receive()
            assert accepted["id"] == 1
            assert not accepted["result"].get("isError")
            await send(owner.encode(tool_call(3, {"query": "next"}), owner.REQUEST_BYTES))
            assert (await receive())["id"] == 3

    asyncio.run(scenario())


def test_stdio_invalid_params_and_non_bmp_near_limit(socket_path, monkeypatch):
    async def scenario():
        task = await start(socket_path, lambda **kw: {"results": [kw]})
        try:
            async with stdio_attachment(monkeypatch, socket_path) as (send, receive):
                await send(
                    owner.encode(
                        tool_call(1, {"query": "x", "limit": 2, "max_results": 3}),
                        owner.REQUEST_BYTES,
                    )
                )
                response = await receive()
                assert response["id"] == 1
                assert response["error"]["code"] == -32602
                near_limit = {"query": "😀" * 10000, "wing": "😀" * 6300}
                spare = owner.REQUEST_BYTES - len(
                    owner.encode(tool_call(4, near_limit), owner.REQUEST_BYTES)
                )
                near_limit["wing"] += "a" * spare
                for identifier, args in enumerate(
                    (
                        {"query": "😀" * 10000},
                        {"query": "😀" * 10000, "wing": "😀" * 6300},
                        near_limit,
                    ),
                    start=2,
                ):
                    # The last case fits stdio, but the private envelope is larger.
                    data = (
                        json.dumps(tool_call(identifier, args), ensure_ascii=False) + "\n"
                    ).encode()
                    assert len(data) <= owner.REQUEST_BYTES
                    await send(data)
                    response = await receive()
                    if identifier == 4:
                        assert response["error"]["code"] == -32602
                    else:
                        assert not response["result"].get("isError")
                        payload = json.loads(response["result"]["content"][0]["text"])
                        assert payload["results"] == [args]
        finally:
            await stop(task)

    asyncio.run(scenario())


def test_disconnected_waiters_release_full_queue_and_connection_bound(socket_path):
    entered, release = threading.Event(), threading.Event()
    calls = []

    def search(**kw):
        calls.append(kw["query"])
        entered.set()
        assert release.wait(10)
        return {"results": [kw]}

    async def scenario():
        service = owner.SearchOwner(search, queue_size=2)
        enqueued = asyncio.Queue()
        enqueue = service.enqueue

        def observe(request, future):
            accepted = enqueue(request, future)
            if accepted:
                enqueued.put_nowait(future)
            return accepted

        service.enqueue = observe
        worker = asyncio.create_task(service.worker())
        socket_path.parent.mkdir(mode=0o700)
        server = await asyncio.start_unix_server(service.handle, str(socket_path))
        socket_path.chmod(0o600)
        writers = []
        try:
            active = asyncio.create_task(owner.forward(socket_path, {"query": "active"}))
            await asyncio.wait_for(enqueued.get(), 5)
            assert await asyncio.to_thread(entered.wait, 5)
            waiters = []
            for i in range(2):
                _, writer = await asyncio.open_unix_connection(str(socket_path))
                writers.append(writer)
                writer.write(owner.encode(request(id=str(i)), owner.REQUEST_BYTES))
                await writer.drain()
                waiters.append(await asyncio.wait_for(enqueued.get(), 5))
            result = await owner.forward(socket_path, {"query": "overload"})
            assert result["error_code"] == "unavailable"
            assert result["retryable"] is True
            # Extra requests on one connection cancel that connection; they cannot
            # acquire another queue slot.
            writers[0].write(owner.encode(request(id="extra"), owner.REQUEST_BYTES))
            await writers[0].drain()
            for writer in writers:
                writer.close()
                await writer.wait_closed()
            await asyncio.wait_for(asyncio.gather(*waiters, return_exceptions=True), 5)
            new = asyncio.create_task(owner.forward(socket_path, {"query": "new"}))
            await asyncio.wait_for(enqueued.get(), 5)
            assert not new.done()
            release.set()
            assert (await asyncio.wait_for(active, 5))["results"]
            assert (await asyncio.wait_for(new, 5))["results"]
            assert calls == ["active", "new"]
        finally:
            release.set()
            for writer in writers:
                writer.close()
            server.close()
            await server.wait_closed()
            await stop(worker)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "uid,mode",
    [
        (0, 0o40755),
        (os.getuid(), 0o40700),
        (0, 0o41777),
        (os.getuid(), 0o40775),
        (os.getuid(), 0o40702),
        (os.getuid() + 1, 0o40700),
        (os.getuid(), 0o120700),
    ],
)
def test_socket_ancestor_policy(uid, mode):
    info = os.stat_result((mode, 1, 1, 1, uid, 0, 0, 0, 0, 0))
    if uid in (0, os.getuid()) and mode in (0o40755, 0o40700):
        owner.check_ancestor(info)
    else:
        with pytest.raises(PermissionError):
            owner.check_ancestor(info)


def test_socket_walk_rejects_writable_ancestor_and_symlink(tmp_path, monkeypatch):
    original = owner.check_ancestor

    # Accept only the existing harness ancestors, then exercise actual entries.
    def check(info):
        if info.st_ino in inodes:
            return
        original(info)

    inodes = {p.stat().st_ino for p in (tmp_path, *tmp_path.parents)}
    monkeypatch.setattr(owner, "check_ancestor", check)
    unsafe = tmp_path / "unsafe"
    unsafe.mkdir(mode=0o700)
    unsafe.chmod(0o777)
    with (
        pytest.raises(PermissionError),
        owner.socket_directory(unsafe / "private" / "s", create=True),
    ):
        pass
    assert not (unsafe / "private").exists()
    target = tmp_path / "target"
    target.mkdir(mode=0o700)
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)
    with (
        pytest.raises(OSError, match="Not a directory|Too many levels"),
        owner.socket_directory(link / "s"),
    ):
        pass


def test_startup_failure_is_sanitized(monkeypatch, capsys):
    from mempalace_code import storage

    secret = "PRIVATE-PALACE-MODEL-DO-NOT-LOG"
    monkeypatch.setattr(owner, "check_ancestor", lambda info: None)
    with contextlib.ExitStack() as stack:
        import tempfile

        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        for exception, reason in (
            (storage.PalaceEmbeddingModelError(secret), "model_unavailable"),
            (PermissionError(secret), "unsafe_socket_path"),
            (RuntimeError(secret), "startup_failed"),
        ):

            def fail(*args, _exception=exception, **kwargs):
                raise _exception

            monkeypatch.setattr(storage, "open_store", fail)
            with pytest.raises(SystemExit):
                owner.main(["--search-server", str(root / "private" / "s"), "--palace", secret])
            output = capsys.readouterr()
            assert secret not in output.err
            assert reason in output.err
            assert "fetch-model" in output.err
            assert not output.out


def test_stale_socket_replaced(socket_path):
    async def scenario():
        socket_path.parent.mkdir(mode=0o700)
        with socket.socket(socket.AF_UNIX) as stale:
            stale.bind(str(socket_path))
            socket_path.chmod(0o600)
        task = await start(socket_path, lambda **kw: {"results": [kw]})
        try:
            assert (await owner.forward(socket_path, {"query": "recovered"}))["results"]
        finally:
            await stop(task)

    asyncio.run(scenario())


def test_default_queue_serves_sixteen_searching_connections(socket_path):
    release = threading.Event()
    entered = threading.Event()

    def search(**kw):
        entered.set()
        assert release.wait(10)
        return {"results": [kw]}

    async def scenario():
        service = owner.SearchOwner(search)
        enqueued = asyncio.Queue()
        enqueue = service.enqueue

        def observe(request, future):
            accepted = enqueue(request, future)
            enqueued.put_nowait(accepted)
            return accepted

        service.enqueue = observe
        worker = asyncio.create_task(service.worker())
        socket_path.parent.mkdir(mode=0o700)
        server = await asyncio.start_unix_server(service.handle, str(socket_path))
        socket_path.chmod(0o600)
        clients = []
        try:
            for index in range(16):
                clients.append(
                    asyncio.create_task(owner.forward(socket_path, {"query": str(index)}))
                )
                assert await asyncio.wait_for(enqueued.get(), 5)
                if index == 0:
                    assert await asyncio.to_thread(entered.wait, 5)
            assert len(service.waiting) == 15
            release.set()
            results = await asyncio.wait_for(asyncio.gather(*clients), 5)
            assert all("results" in result for result in results)
        finally:
            release.set()
            server.close()
            await server.wait_closed()
            await stop(worker)
            await asyncio.gather(*clients, return_exceptions=True)

    asyncio.run(scenario())


def test_bad_id_rejected_and_next_client_searches_on_same_owner(socket_path):
    async def scenario():
        calls = []
        task = await start(socket_path, lambda **kw: calls.append(kw) or {"results": [kw]})
        try:
            reader, writer = await asyncio.open_unix_connection(str(socket_path))
            writer.write((json.dumps(request(id="\ud800")) + "\n").encode("ascii"))
            await writer.drain()
            raw = await asyncio.wait_for(reader.readline(), 5)
            assert b"\\ud800" in raw
            response = json.loads(raw.decode("utf-8"))
            assert response["id"] == "\ud800"
            assert response["result"]["error_code"] == "invalid_request"
            writer.close()
            await writer.wait_closed()
            assert calls == []
            assert await asyncio.wait_for(owner.forward(socket_path, {"query": "next"}), 5) == {
                "results": [{"query": "next"}]
            }
            assert calls == [{"query": "next"}]
        finally:
            await stop(task)

    asyncio.run(scenario())


def test_worker_survives_unexpected_per_request_exception(socket_path):
    def search(query):
        return {"results": [object() if query == "bad" else query]}

    async def scenario():
        task = await start(socket_path, search)
        try:
            result = await asyncio.wait_for(owner.forward(socket_path, {"query": "bad"}), 5)
            assert result["error_code"] == "unavailable"
            assert result["retryable"] is True
            assert await asyncio.wait_for(owner.forward(socket_path, {"query": "next"}), 5) == {
                "results": ["next"]
            }
        finally:
            await stop(task)

    asyncio.run(scenario())


@pytest.mark.parametrize("encoding", ["ascii", "latin-1"])
def test_stdio_binary_utf8_with_non_utf8_stdout_and_next_request(encoding):
    script = """
import asyncio
from pathlib import Path
from mempalace_code import search_owner as owner
async def forward(path, arguments):
    return {"results": [arguments["query"]]}
owner.forward = forward
asyncio.run(owner.attach(Path("unused")))
"""

    async def scenario():
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-c",
            script,
            env={**os.environ, "PYTHONIOENCODING": encoding},
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            assert process.stdin is not None
            assert process.stdout is not None
            for identifier, query in (("\ud800", "rejected"), (1, "café Кириллица"), (2, "次")):
                process.stdin.write(
                    (json.dumps(tool_call(identifier, {"query": query})) + "\n").encode("ascii")
                )
                await process.stdin.drain()
                raw = await asyncio.wait_for(process.stdout.readline(), 5)
                response = json.loads(raw.decode("utf-8"))
                assert response["id"] == identifier
                if isinstance(identifier, str):
                    assert response["error"]["code"] == -32600
                    assert b"\\ud800" in raw
                else:
                    assert query.encode("utf-8") in raw
                    payload = json.loads(response["result"]["content"][0]["text"])
                    assert payload["results"] == [query]
            process.stdin.close()
            _, stderr = await asyncio.wait_for(process.communicate(), 5)
            assert process.returncode == 0, stderr
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()

    asyncio.run(scenario())


def test_foreign_entry_refuses_start_without_unlinking_bound_socket(socket_path):
    async def scenario():
        socket_path.parent.mkdir(mode=0o700)
        foreign = socket_path.parent / "foreign"
        foreign.write_text("belongs to another service")
        with socket.socket(socket.AF_UNIX) as bound:
            bound.bind(str(socket_path))
            socket_path.chmod(0o600)
            inode = socket_path.stat().st_ino
            with pytest.raises(PermissionError, match="not_dedicated"):
                await owner.serve(socket_path, lambda **kw: {})
            assert socket_path.stat().st_ino == inode
            assert foreign.read_text() == "belongs to another service"

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "permission",
    [
        "write",
        "add_file",
        "append",
        "add_subdirectory",
        "delete",
        "delete_child",
        "writeattr",
        "writeextattr",
        "writesecurity",
        "chown",
    ],
)
@pytest.mark.parametrize(
    "principal", ["group:UUID:everyone:12", "user:UUID:other:502", "user:UUID::"]
)
def test_darwin_acl_rejects_foreign_write_grants(permission, principal):
    assert owner.unsafe_darwin_acl(f"!#acl 1\n{principal}:allow,inherited:{permission}\n", 501)


@pytest.mark.parametrize(
    "text",
    [
        "!#acl 1\n",
        "!#acl 1 no_inherit\n",
        "!#acl 1\ngroup:UUID:everyone:12:deny:delete\n",
        "!#acl 1\nuser:UUID:current:501:allow:write,append,chown\n",
        "!#acl 1\ngroup:UUID:everyone:12:allow:read,execute,readattr,readsecurity\n",
        "!#acl 1\nuser:UUID:::deny:write\n",
        "!#acl 1\nuser:UUID:other:502:allow\n",
    ],
)
def test_darwin_acl_accepts_deny_read_and_current_user(text):
    assert not owner.unsafe_darwin_acl(text, 501)


@pytest.mark.parametrize(
    "text", ["", "!#acl 2\n", "!#acl 1\nunknown\n", "!#acl 1\nuser:UUID:::unknown:write\n"]
)
def test_darwin_acl_malformed_refused(text):
    with pytest.raises(PermissionError, match="unreadable"):
        owner.unsafe_darwin_acl(text, 501)


@pytest.mark.parametrize("outcome", ["present", "absent", "read_error", "text_error"])
def test_darwin_acl_native_result_and_cleanup(monkeypatch, outcome):
    import ctypes
    import errno
    from types import SimpleNamespace
    from unittest.mock import Mock

    data = b"!#acl 1\ngroup:UUID:everyone:12:deny:delete\n"
    buffer = ctypes.create_string_buffer(data)

    def get_acl(fd, kind):
        assert (fd, kind) == (42, 0x100)
        if outcome in ("absent", "read_error"):
            ctypes.set_errno(errno.ENOENT if outcome == "absent" else errno.EACCES)
            return None
        return 123

    def to_text(acl, length):
        assert acl == 123
        if outcome == "text_error":
            return None
        ctypes.cast(length, ctypes.POINTER(ctypes.c_ssize_t)).contents.value = len(data)
        return ctypes.addressof(buffer)

    libc = SimpleNamespace(
        acl_get_fd_np=Mock(side_effect=get_acl),
        acl_to_text=Mock(side_effect=to_text),
        acl_free=Mock(),
    )
    monkeypatch.setattr(ctypes, "CDLL", lambda *args, **kwargs: libc)
    # A stale errno from an earlier call must not determine this result.
    ctypes.set_errno(errno.ENOENT)
    if outcome in ("read_error", "text_error"):
        with pytest.raises(PermissionError, match="unreadable"):
            owner.darwin_acl_text(42)
    else:
        assert owner.darwin_acl_text(42) == ("!#acl 1\n" if outcome == "absent" else data.decode())
    assert [call.args[0] for call in libc.acl_free.call_args_list] == (
        [ctypes.addressof(buffer), 123]
        if outcome == "present"
        else [123]
        if outcome == "text_error"
        else []
    )


@pytest.mark.parametrize("at_leaf", [False, True])
def test_darwin_acl_decision_for_every_directory(socket_path, monkeypatch, at_leaf):
    socket_path.parent.mkdir(mode=0o700)
    target = socket_path.parent if at_leaf else socket_path.parent.parent
    target_inode = target.stat().st_ino
    seen = []

    def acl_text(fd):
        inode = os.fstat(fd).st_ino
        seen.append(inode)
        if inode == target_inode:
            return "!#acl 1\ngroup:UUID:everyone:12:allow:delete_child\n"
        return "!#acl 1\ngroup:UUID:everyone:12:deny:delete\n"

    monkeypatch.setattr(owner, "darwin_acl_text", acl_text)
    monkeypatch.setattr(owner.sys, "platform", "darwin")
    with (
        pytest.raises(PermissionError, match="unsafe_socket_acl"),
        owner.socket_directory(socket_path),
    ):
        pass
    assert seen == [p.stat().st_ino for p in reversed((target, *target.parents))]
    seen.clear()
    monkeypatch.setattr(owner.sys, "platform", "linux")
    with owner.socket_directory(socket_path):
        pass
    assert seen == []


def test_attached_literal_evidence(socket_path, monkeypatch, collection):
    from mempalace_code.searcher import _search_memories_in_store

    collection.add(ids=["one"], documents=["route_v2"], metadatas=[{"wing": "dev"}])

    def search(query, **kwargs):
        return _search_memories_in_store(collection, query, None, None, 1)

    async def scenario():
        task = await start(socket_path, search)
        try:
            async with stdio_attachment(monkeypatch, socket_path) as (send, receive):
                for i, query in enumerate(("route_v3", "route_v2", "what route"), 1):
                    await send(owner.encode(tool_call(i, {"query": query}), owner.REQUEST_BYTES))
                    payload = json.loads((await receive())["result"]["content"][0]["text"])
                    assert payload == search(query)
                    assert "literal_evidence" in payload
        finally:
            await stop(task)

    asyncio.run(scenario())
