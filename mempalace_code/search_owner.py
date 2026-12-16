"""Opt-in Unix search owner prototype; no private fallback models in attachments."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import errno
import json
import math
import os
import signal
import socket
import stat
import struct
import sys
import time
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .search_scope import ScopeError, SearchScope, add_scope_arguments, local_identity

if TYPE_CHECKING:
    from collections.abc import Callable

REQUEST_BYTES = 64 * 1024
RESPONSE_BYTES = 1024 * 1024
DEADLINE_SECONDS = 30.0
QUEUE_SIZE = 16
MAX_CONNECTIONS = 32


class SocketInUseError(RuntimeError):
    """The configured endpoint already has a listener."""


def failure(code: str, *, retryable: bool = False) -> dict:
    return {"error": code, "error_code": code, "retryable": retryable}


def private_path(path: Path, mode: int, kind: str) -> None:
    info = path.lstat()
    predicate = stat.S_ISDIR if kind == "directory" else stat.S_ISSOCK
    if (
        info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != mode
        or not predicate(info.st_mode)
    ):
        raise PermissionError(f"Expected owner-only {kind} with mode {mode:o}: {path}")


def check_ancestor(info: os.stat_result) -> None:
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid not in (0, os.getuid())
        or info.st_mode & 0o022
    ):
        raise PermissionError("unsafe_socket_ancestor")


def darwin_acl_text(fd: int) -> str:
    import ctypes

    libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    libc.acl_get_fd_np.argtypes = [ctypes.c_int, ctypes.c_int]
    libc.acl_get_fd_np.restype = ctypes.c_void_p
    libc.acl_to_text.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ssize_t)]
    libc.acl_to_text.restype = ctypes.c_void_p
    libc.acl_free.argtypes = [ctypes.c_void_p]
    libc.acl_free.restype = ctypes.c_int
    # ACL_TYPE_EXTENDED, from Darwin's sys/acl.h; use the pinned directory fd.
    ctypes.set_errno(0)
    acl = libc.acl_get_fd_np(fd, 0x100)
    if not acl:
        # On an open fd, Darwin reports an absent FILESEC_ACL as ENOENT.
        if ctypes.get_errno() == errno.ENOENT:
            return "!#acl 1\n"
        raise PermissionError("socket_acl_unreadable")
    try:
        length = ctypes.c_ssize_t()
        text = libc.acl_to_text(acl, ctypes.byref(length))
        if not text:
            raise PermissionError("socket_acl_unreadable")
        try:
            return ctypes.string_at(text, length.value).decode("utf-8")
        finally:
            libc.acl_free(text)
    finally:
        libc.acl_free(acl)


def unsafe_darwin_acl(text: str, uid: int) -> bool:
    """Read Apple's acl_to_text format, refusing unknown or malformed entries."""
    lines = text.splitlines()
    if not lines or lines[0].split()[:2] != ["!#acl", "1"]:
        raise PermissionError("socket_acl_unreadable")
    writes = {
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
    }
    for line in lines[1:]:
        fields = line.split(":")
        if len(fields) not in (5, 6) or fields[0] not in ("user", "group"):
            raise PermissionError("socket_acl_unreadable")
        action = fields[4].split(",")[0]
        if action not in ("allow", "deny"):
            raise PermissionError("socket_acl_unreadable")
        permissions = set(fields[5].split(",")) if len(fields) == 6 else set()
        current_user = fields[0] == "user" and fields[3] == str(uid)
        if action == "allow" and permissions & writes and not current_user:
            return True
    return False


def check_directory_acl(fd: int) -> None:
    if sys.platform == "darwin" and unsafe_darwin_acl(darwin_acl_text(fd), os.getuid()):
        raise PermissionError("unsafe_socket_acl")


@contextlib.contextmanager
def socket_directory(path: Path, *, create: bool = False):
    """Pin a directory through a no-symlink walk of trusted ancestors."""
    parent = path.absolute().parent
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(parent.anchor, flags)
    try:
        check_ancestor(os.fstat(fd))
        check_directory_acl(fd)
        parts = parent.parts[1:]
        for index, part in enumerate(parts):
            if create and index == len(parts) - 1:
                with contextlib.suppress(FileExistsError):
                    os.mkdir(part, mode=0o700, dir_fd=fd)
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            check_ancestor(os.fstat(fd))
            check_directory_acl(fd)
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise PermissionError("unsafe_socket_directory")
        yield fd
    finally:
        os.close(fd)


def peer_uid(connection: Any) -> int:
    if sys.platform == "darwin":
        # LOCAL_PEERCRED is a xucred: version, effective uid, group count, groups.
        data = connection.getsockopt(0, 1, 80)
        version, uid = struct.unpack_from("=II", data)
        if version != 0:
            raise PermissionError("Unsupported peer credential version")
        return uid
    if sys.platform.startswith("linux"):
        data = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        return struct.unpack("=iII", data)[1]
    raise PermissionError("Peer credentials unsupported on this platform")


def check_peer(connection: Any) -> None:
    if peer_uid(connection) != os.getuid():
        raise PermissionError("Search owner peer uid mismatch")


def encode(value: dict, limit: int) -> bytes:
    text = json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n"
    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError:
        data = (json.dumps(value, allow_nan=False) + "\n").encode("utf-8")
    if len(data) > limit:
        raise ValueError("Message exceeds size limit")
    return data


async def read_message(reader: asyncio.StreamReader, limit: int) -> dict:
    data = await reader.readline()
    if not data or len(data) > limit or not data.endswith(b"\n"):
        raise ValueError("Missing or oversized message")
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError("Expected object")
    return value


def validate_request(request: dict) -> None:
    from .mcp.tools.search import TOOL_SPECS

    if set(request) - {"project_identity"} != {"id", "deadline", "arguments", "tool"}:
        raise ValueError("Invalid request fields")
    if "project_identity" in request:
        from .search_scope import IDENTITY_BYTES

        identity = request["project_identity"]
        if not isinstance(identity, str) or len(identity.encode("utf-8")) > IDENTITY_BYTES:
            raise ValueError("Invalid project identity")
    if request["tool"] != "mempalace_search":
        raise ValueError("Only mempalace_search is allowed")
    if not isinstance(request["id"], str) or not 1 <= len(request["id"]) <= 64:
        raise ValueError("Invalid request id")
    request["id"].encode("utf-8")
    deadline = request["deadline"]
    if type(deadline) not in (int, float) or (
        isinstance(deadline, float) and not math.isfinite(deadline)
    ):
        raise ValueError("Invalid deadline")
    now = time.monotonic()
    if not now < deadline <= now + DEADLINE_SECONDS:
        raise ValueError("Expired or excessive deadline")
    args = request["arguments"]
    schema = TOOL_SPECS["mempalace_search"]["input_schema"]
    if not isinstance(args, dict) or "query" not in args or set(args) - set(schema["properties"]):
        raise ValueError("Invalid search arguments")
    for key, value in args.items():
        prop = schema["properties"][key]
        if prop["type"] == "string":
            if not isinstance(value, str) or len(value) > prop.get("maxLength", 10_000):
                raise ValueError("Invalid text argument")
            value.encode("utf-8")
        elif type(value) is not int or not prop["minimum"] <= value <= prop["maximum"]:
            raise ValueError("Invalid result limit")
    if not args["query"].strip():
        raise ValueError("Blank query")
    if "limit" in args and "max_results" in args and args["limit"] != args["max_results"]:
        raise ValueError("Conflicting result limits")


class SearchOwner:
    def __init__(
        self,
        search: Callable[..., dict],
        queue_size: int = QUEUE_SIZE,
        scope: SearchScope | None = None,
    ):
        self.search = search
        self.scope = scope
        self.waiting: OrderedDict[asyncio.Future, dict] = OrderedDict()
        self.available = asyncio.Event()
        self.queue_size = queue_size
        self.connections = 0

    def enqueue(self, request: dict, future: asyncio.Future) -> bool:
        # Cancellation callbacks run on the next loop turn; capacity also excludes
        # futures cancelled in this turn.
        for old in list(self.waiting):
            if old.done():
                self.waiting.pop(old, None)
        if len(self.waiting) >= self.queue_size:
            return False
        self.waiting[future] = request
        future.add_done_callback(lambda done: self.waiting.pop(done, None))
        self.available.set()
        return True

    def execute(self, request: dict) -> bytes:
        try:
            kwargs = dict(request["arguments"])
            if self.scope is not None or "project_identity" in request:
                policy = self.scope or SearchScope()
                kwargs["allowed_wings"] = policy.allowed_wings(request.get("project_identity"))
            result = self.search(**kwargs)
        except ScopeError as exc:
            result = failure(str(exc))
        except Exception as exc:
            from .storage import PalaceEmbeddingModelError

            if isinstance(exc, PalaceEmbeddingModelError) or isinstance(
                exc.__cause__, PalaceEmbeddingModelError
            ):
                result = failure("owner_restart_required")
                result["error"] = "Palace embedding model changed; restart the search owner"
            else:
                result = failure("unavailable", retryable=True)
        try:
            return encode({"id": request["id"], "result": result}, RESPONSE_BYTES)
        except (ValueError, UnicodeError, RecursionError):
            return encode(
                {"id": request["id"], "result": failure("response_too_large")}, RESPONSE_BYTES
            )

    async def worker(self) -> None:
        while True:
            await self.available.wait()
            if not self.waiting:
                self.available.clear()
                continue
            future, request = self.waiting.popitem(last=False)
            if not self.waiting:
                self.available.clear()
            if future.done():
                continue
            try:
                if request["deadline"] <= time.monotonic():
                    data = encode(
                        {"id": request["id"], "result": failure("unavailable", retryable=True)},
                        RESPONSE_BYTES,
                    )
                else:
                    data = await asyncio.to_thread(self.execute, request)
                if request["deadline"] <= time.monotonic():
                    data = encode(
                        {"id": request["id"], "result": failure("unavailable", retryable=True)},
                        RESPONSE_BYTES,
                    )
            except Exception:
                data = encode(
                    {"id": request["id"], "result": failure("unavailable", retryable=True)},
                    RESPONSE_BYTES,
                )
            if not future.done():
                future.set_result(data)

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.connections += 1
        future = None
        disconnected = None
        request = {}
        try:
            check_peer(writer.get_extra_info("socket"))
            if self.connections > MAX_CONNECTIONS:
                return
            async with asyncio.timeout(DEADLINE_SECONDS):
                request = await read_message(reader, REQUEST_BYTES)
                validate_request(request)
                future = asyncio.get_running_loop().create_future()
                if not self.enqueue(request, future):
                    data = encode(
                        {"id": request["id"], "result": failure("unavailable", retryable=True)},
                        RESPONSE_BYTES,
                    )
                else:
                    disconnected = asyncio.create_task(reader.read(1))
                    async with asyncio.timeout(max(0, request["deadline"] - time.monotonic())):
                        done, _ = await asyncio.wait(
                            (future, disconnected), return_when=asyncio.FIRST_COMPLETED
                        )
                        if disconnected in done:
                            return
                        data = future.result()
                writer.write(data)
                await writer.drain()
        except (ValueError, UnicodeError, RecursionError):
            with contextlib.suppress(ConnectionError):
                writer.write(
                    encode(
                        {"id": request.get("id"), "result": failure("invalid_request")},
                        RESPONSE_BYTES,
                    )
                )
                await writer.drain()
        except (TimeoutError, ConnectionError, PermissionError):
            pass
        finally:
            if future is not None:
                future.cancel()
            if disconnected is not None:
                disconnected.cancel()
            writer.close()
            try:
                async with asyncio.timeout(1):
                    await writer.wait_closed()
            except (ConnectionError, TimeoutError):
                writer.transport.abort()
            self.connections -= 1


async def forward(path: Path, arguments: dict, project_identity: str | None = None) -> dict:
    writer = None
    request = {
        "id": uuid.uuid4().hex,
        "tool": "mempalace_search",
        "deadline": time.monotonic() + DEADLINE_SECONDS - 0.1,
        "arguments": arguments,
    }
    if project_identity is not None:
        request["project_identity"] = project_identity
    try:
        validate_request(request)
        data = encode(request, REQUEST_BYTES)
    except (ValueError, UnicodeError, RecursionError):
        return failure("invalid_request")
    try:
        async with asyncio.timeout(DEADLINE_SECONDS):
            with socket_directory(path):
                pass
            private_path(path, 0o600, "socket")
            reader, writer = await asyncio.open_unix_connection(str(path), limit=RESPONSE_BYTES)
            check_peer(writer.get_extra_info("socket"))
            writer.write(data)
            await writer.drain()
            response = await read_message(reader, RESPONSE_BYTES)
            if response.get("id") != request["id"] or not isinstance(response.get("result"), dict):
                raise ValueError("Invalid owner response")
            return response["result"]
    except (OSError, ValueError, TimeoutError, RecursionError):
        return failure("unavailable", retryable=True)
    finally:
        if writer is not None:
            writer.close()
            try:
                async with asyncio.timeout(1):
                    await writer.wait_closed()
            except (ConnectionError, TimeoutError):
                writer.transport.abort()


async def attach(path: Path, project_identity: str | None = None) -> None:
    from .mcp.dispatch import handle_request
    from .mcp.tools.search import TOOL_SPECS

    reader = asyncio.StreamReader(limit=REQUEST_BYTES)
    transport, _ = await asyncio.get_running_loop().connect_read_pipe(
        lambda: asyncio.StreamReaderProtocol(reader), sys.stdin.buffer
    )
    spec = TOOL_SPECS["mempalace_search"]
    pending: dict[Any, asyncio.Task] = {}

    async def respond(request: dict) -> None:
        captured = {}

        def capture(**kwargs):
            captured.update(kwargs)
            return {}

        registry = {"mempalace_search": {**spec, "handler": capture}}
        response = handle_request(request, active_registry=registry)
        if captured:
            payload = (
                await forward(path, captured)
                if project_identity is None
                else await forward(path, captured, project_identity)
            )
            if payload.get("error_code") == "invalid_request":
                response = {
                    "jsonrpc": "2.0",
                    "id": request.get("id"),
                    "error": {"code": -32602, "message": "Invalid params"},
                }
            else:
                registry["mempalace_search"]["handler"] = lambda **_kwargs: payload
                response = handle_request(request, active_registry=registry)
        if response is not None:
            write_stdio(response)

    try:
        while True:
            try:
                line = await read_stdio_line(reader)
                if not line:
                    break
                if len(line) > REQUEST_BYTES:
                    raise ValueError("Oversized request")
                request = json.loads(line)
                if not isinstance(request, dict):
                    raise ValueError("Expected object")
                for key in list(pending):
                    if pending[key].done():
                        with contextlib.suppress(asyncio.CancelledError):
                            pending.pop(key).result()
                req_id = request.get("id")
                if req_id is not None and type(req_id) not in (str, int):
                    raise ValueError("Invalid id")
                if isinstance(req_id, str):
                    try:
                        req_id.encode("utf-8")
                    except UnicodeEncodeError:
                        write_stdio(
                            {
                                "jsonrpc": "2.0",
                                "id": req_id,
                                "error": {"code": -32600, "message": "Invalid request id"},
                            }
                        )
                        continue
                if request.get("method") == "notifications/cancelled":
                    params = request.get("params", {})
                    cancelled_id = params.get("requestId") if isinstance(params, dict) else None
                    if isinstance(cancelled_id, (str, int)) and cancelled_id in pending:
                        pending[cancelled_id].cancel()
                        await asyncio.sleep(0)
                    continue
                if "id" not in request:
                    continue
                if request.get("method") != "tools/call":
                    await respond(request)
                    continue
                if req_id in pending or len(pending) >= 1:
                    response = {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {
                            "code": -32000,
                            "message": "unavailable",
                            "data": {"retryable": True},
                        },
                    }
                    write_stdio(response)
                    continue
                task = asyncio.create_task(respond(request))
                pending[req_id] = task
                # Let local protocol replies complete before reading the next buffered line.
                await asyncio.sleep(0)
            except (ValueError, UnicodeError, RecursionError):
                write_stdio(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": "Invalid or oversized request"},
                    }
                )
    finally:
        transport.close()
        tasks = list(pending.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def write_stdio(response: dict) -> None:
    sys.stdout.buffer.write(encode(response, 4 * RESPONSE_BYTES))
    sys.stdout.buffer.flush()


async def read_stdio_line(reader: asyncio.StreamReader) -> bytes:
    # readuntil preserves buffered data on a limit error, allowing bounded drain
    # through exactly this newline without consuming the following request.
    oversized = False
    while True:
        try:
            line = await reader.readuntil(b"\n")
            if oversized or len(line) > REQUEST_BYTES:
                raise ValueError("Oversized request")
            return line
        except asyncio.LimitOverrunError as exc:
            oversized = True
            await reader.readexactly(exc.consumed)
        except asyncio.IncompleteReadError as exc:
            if oversized or exc.partial:
                raise ValueError("Incomplete request") from None
            return b""


def remove_stale_socket(path: Path, directory_fd: int) -> None:
    try:
        info = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
    except FileNotFoundError:
        return
    if (
        not stat.S_ISSOCK(info.st_mode)
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != 0o600
    ):
        raise PermissionError("unsafe_existing_socket")
    with socket.socket(socket.AF_UNIX) as probe:
        probe.settimeout(1)
        try:
            probe.connect(str(path))
        except OSError as exc:
            if exc.errno != errno.ECONNREFUSED:
                raise SocketInUseError("socket_in_use") from None
        else:
            raise SocketInUseError("socket_in_use")
    current = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
    if (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino):
        raise RuntimeError("socket_changed")
    os.unlink(path.name, dir_fd=directory_fd)


async def serve(
    path: Path,
    search: Callable[..., dict] | None = None,
    *,
    prepare: Callable[[], Callable[..., dict]] | None = None,
    ready: Callable = lambda: None,
    scope: SearchScope | None = None,
) -> None:
    import fcntl

    with socket_directory(path, create=True) as directory_fd:
        fd = os.open(
            path.name + ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600, dir_fd=directory_fd
        )
        try:
            info = os.fstat(fd)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) != 0o600
            ):
                raise PermissionError("unsafe_owner_lock")
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if set(os.listdir(directory_fd)) - {path.name, path.name + ".lock"}:
                raise PermissionError("socket_directory_not_dedicated")
            remove_stale_socket(path, directory_fd)
            if prepare is not None:
                search = prepare()
            assert search is not None
            owner = SearchOwner(search, scope=scope)
            server = None
            worker = None
            bound = None
            listener = socket.socket(socket.AF_UNIX)
            try:
                mask = os.umask(0o177)
                try:
                    listener.bind(str(path))
                finally:
                    os.umask(mask)
                bound = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
                listener.listen(MAX_CONNECTIONS)
                listener.setblocking(False)
                server = await asyncio.start_unix_server(
                    owner.handle, sock=listener, limit=REQUEST_BYTES
                )
                worker = asyncio.create_task(owner.worker())
                ready()
                async with server:
                    await server.serve_forever()
            finally:
                listener.close()
                if server is not None:
                    server.close()
                    await server.wait_closed()
                if worker is not None:
                    worker.cancel()
                    await asyncio.gather(worker, return_exceptions=True)
                if bound is not None:
                    with contextlib.suppress(FileNotFoundError):
                        current = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
                        if (current.st_dev, current.st_ino) == (bound.st_dev, bound.st_ino):
                            os.unlink(path.name, dir_fd=directory_fd)
        finally:
            os.close(fd)


def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--search-server", metavar="SOCKET", type=Path)
    modes.add_argument("--search-owner", metavar="SOCKET", type=Path)
    parser.add_argument("--palace", type=Path)
    parser.add_argument("--tools")
    add_scope_arguments(parser)
    args = parser.parse_args(argv)
    if args.search_owner:
        if args.tools != "search" or args.palace is not None:
            parser.error(
                "attachments require --tools=search and no --palace (owner selects palace)"
            )
        if args.search_scope_config is not None:
            parser.error("attachment policy belongs to the owner")
        identity = local_identity() if args.project_scope else args.project_identity
        asyncio.run(attach(args.search_owner.absolute(), identity))
        return
    if args.palace is None or args.tools is not None:
        parser.error("owner requires --palace and does not accept --tools")

    if args.project_identity is not None:
        parser.error("owner receives project identity per request")
    if args.search_scope_config is not None and not args.project_scope:
        parser.error("--search-scope-config requires --project-scope on the owner")

    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"

    from .mcp.dispatch import _maintenance_message
    from .operation_lock import OperationLock, owner_palace_kwargs
    from .searcher import _search_memories_in_store
    from .storage import open_store
    from .taxonomy_filters import validate_wing_room_against_taxonomy

    try:
        lock = OperationLock.default()
        maintenance = lock.path.with_name("live-wing-migration.json")
        with lock.acquire_shared("search-owner", **owner_palace_kwargs(lock, str(args.palace))):
            if _maintenance_message(maintenance) is not None:
                raise RuntimeError("MemPalace maintenance is active")

            def prepare():
                store = open_store(str(args.palace), create=False, read_only=True)
                store._require_table()
                store._search_embedder = True
                store._ensure_embedder()
                store._retained_embed_model = store.embed_model

                def search(
                    query, limit=5, max_results=None, wing=None, room=None, allowed_wings=None
                ):
                    if allowed_wings is None and (wing or room):
                        error = validate_wing_room_against_taxonomy(
                            store.count_by_pair("wing", "room"), wing, room
                        )
                        if error is not None:
                            return error
                    return _search_memories_in_store(
                        store,
                        query,
                        wing,
                        room,
                        max_results if max_results is not None else limit,
                        allowed_wings=allowed_wings,
                    )

                return search

            async def run():
                task = asyncio.current_task()
                assert task is not None
                loop = asyncio.get_running_loop()
                for sig in (signal.SIGTERM, signal.SIGINT):
                    loop.add_signal_handler(sig, task.cancel)
                await serve(
                    args.search_server.absolute(),
                    prepare=prepare,
                    scope=SearchScope(args.search_scope_config) if args.project_scope else None,
                    ready=lambda: print("Search owner ready", file=sys.stderr, flush=True),
                )

            with contextlib.suppress(asyncio.CancelledError):
                asyncio.run(run())
    except Exception as exc:
        from .storage import CanonicalModelCacheError, PalaceEmbeddingModelError

        if isinstance(exc, (CanonicalModelCacheError, PalaceEmbeddingModelError)):
            reason = "model_unavailable"
        elif isinstance(exc, SocketInUseError):
            reason = "socket_in_use"
        elif isinstance(exc, PermissionError):
            reason = "unsafe_socket_path"
        elif isinstance(exc, BlockingIOError):
            reason = "owner_locked"
        else:
            reason = "startup_failed"
        print(
            f"Search owner startup refused: {reason}. Check the dedicated private socket "
            "directory and existing listener; verify the palace and run explicit "
            "mempalace-code fetch-model if needed, then restart the owner.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
