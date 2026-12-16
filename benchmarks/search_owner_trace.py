"""Observe synthetic load in the real MCP launcher. Keep the local trace private."""

import json
import os
import sys
from time import monotonic, process_time
from unittest.mock import patch

from profile_workloads import Probe

from mempalace_code import mcp_launcher, search_owner


def main():
    """Log each wire attempt, admission decision and serialized native execution."""
    with open(sys.argv[1], "a", buffering=1) as log, Probe() as probe:

        def emit(event, **data):
            log.write(
                json.dumps(dict(event=event, pid=os.getpid(), time=monotonic(), **data)) + "\n"
            )

        args = sys.argv[2:]
        server = "--search-server" in args
        emit("launch", package=search_owner.__file__, server=server)
        if not server:
            encode = search_owner.encode

            def observe(value, limit):
                raw = encode(value, limit)
                if "deadline" in value:
                    emit("forward", uid=value["id"], args=value["arguments"])
                return raw

            with patch.object(search_owner, "encode", observe):
                mcp_launcher.main(args)
            emit(
                "exit",
                models=sorted(
                    set(sys.modules) & {"fastembed", "onnxruntime", "sentence_transformers"}
                ),
            )
            return

        from mempalace_code import storage

        owner = search_owner.SearchOwner
        handle = owner.handle
        read = search_owner.read_message
        admitted = set()
        peak = 0

        # connections includes rejected handlers until wait_closed returns.
        # Only admitted handlers reach read_message on the server.
        async def track(reader, limit):
            nonlocal peak
            admitted.add(reader)
            peak = max(peak, len(admitted))
            return await read(reader, limit)

        async def connection(self, reader, writer):
            try:
                await handle(self, reader, writer)
            finally:
                admitted.discard(reader)

        enqueue = owner.enqueue
        execute = owner.execute
        probe.storage(storage)
        query = storage.LanceStore.query

        def scoped(store, *args, **kwargs):
            emit("predicate", where=kwargs.get("where"), store=id(store))
            return query(store, *args, **kwargs)

        def admit(self, request, future):
            stamp = monotonic()
            accepted = enqueue(self, request, future)
            uid = request["id"]
            emit(
                "enqueue",
                uid=uid,
                at=stamp,
                accepted=accepted,
                waiting=len(self.waiting),
                connections=self.connections,
                capacity=self.queue_size,
            )
            if accepted:

                def finished(done):
                    if done.cancelled():
                        emit("cancel", uid=uid, waiting=len(self.waiting))

                future.add_done_callback(finished)
            return accepted

        def run(self, request):
            start, cpu = monotonic(), process_time()
            before = probe.ns.copy()
            emit("start", uid=request["id"], at=start)
            result = execute(self, request)
            emit(
                "finish",
                uid=request["id"],
                cpu=process_time() - cpu,
                embed=(probe.ns["embed"] - before["embed"]) / 1e9,
                query=(probe.ns["query"] - before["query"]) / 1e9,
                counts=dict(probe.count),
                code=json.loads(result)["result"].get("error_code"),
            )
            return result

        with (
            patch.object(owner, "handle", connection),
            patch.object(search_owner, "read_message", track),
            patch.object(owner, "enqueue", admit),
            patch.object(owner, "execute", run),
            patch.object(storage.LanceStore, "query", scoped),
        ):
            mcp_launcher.main(args)
        emit("shutdown", peak_admitted=peak, **probe.data())


if __name__ == "__main__":
    main()
