"""Fixed offers through independent scoped MCP attachments on Linux.

Run with the target interpreter, disposable HOME, pre-fetched HF_HOME and a new
short directory under trusted ancestors. For example from benchmarks/ run
python search_owner_load.py "$PRIVATE_ROOT/run1". Keep output private. Run
python search_owner_results.py on that directory after shutdown. The
trace includes local paths. Every window is followed by drain and freshness
checks. Compare identical schedules, counting even unsent offers as failures.
"""

import argparse
import heapq
import json
import os
import random
import selectors
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from time import monotonic, sleep

QUERY = "glacier_surcharge distance winter freight premium for frozen routes in zone 0"
PATTERNS = ("staggered", "sustained", "synchronized")


def schedule(pattern, clients, rounds, period):
    """Offer once per client per period, independent of earlier responses."""
    fraction = {"staggered": 0.5, "sustained": 1, "synchronized": 0}[pattern]
    order = list(range(clients))
    rng = random.Random(42)
    for wave in range(rounds):
        if wave == 0 or pattern == "synchronized":
            rng.shuffle(order)
        for slot, client in enumerate(order):
            yield period * (wave + slot * fraction / clients), client


def classify(response, expected):
    """Only explicit retryable unavailable counts as refusal. Verify the sole hit."""
    result = response.get("result", {})
    content = result.get("content", [])
    if "error" in response or len(content) != 1 or content[0].get("type") != "text":
        return "invalid"
    payload = json.loads(content[0]["text"])
    if result.get("isError") is True:
        if payload.get("retryable") is True and payload == {
            "error": "unavailable",
            "error_code": "unavailable",
            "retryable": True,
        }:
            return "refused"
        return "error"
    hits = payload.get("results", [])
    if (
        payload.get("query") != QUERY
        or "error" in payload
        or len(hits) != 1
        or any(hits[0].get(k) != v for k, v in expected.items())
    ):
        return "wrong"
    return "correct"


def summarize(rows, clients, duration):
    """Report useful rate in the fixed window and after drain. Keep retries separate."""
    first = [r for r in rows if not r["attempt"]]
    served = [r for r in first if r["outcome"] == "correct"]
    wins = [sum(r["client"] == c for r in served) for c in range(clients)]
    inside = sum(r["end"] <= duration for r in served)
    return dict(
        offered=len(first),
        correct=len(served),
        fraction=len(served) / len(first),
        in_window=inside,
        correct_s=inside / duration,
        drained_s=len(served) / max(duration, max(r["end"] for r in first)),
        refused=sum(r["outcome"] == "refused" for r in first),
        missed=sum(r["outcome"] == "busy" for r in first),
        wins=wins,
        jain=sum(wins) ** 2 / (clients * sum(x * x for x in wins)) if served else None,
    )


def request(n, **fields):
    return dict(
        jsonrpc="2.0",
        id=n,
        method="tools/call",
        params=dict(name="mempalace_search", arguments=dict(query=QUERY, limit=1, **fields)),
    )


def run_window(sessions, expected, writer, pattern, rounds, period, retry=False):
    """Multiplex fixed arrivals and responses. Never queue work behind a busy client."""
    n = len(sessions)
    duration = rounds * period
    offers = [(due, i, c, 0) for i, (due, c) in enumerate(schedule(pattern, n, rounds, period))]
    heapq.heapify(offers)
    rows = []
    pending = {}
    rng = random.Random(7)
    delays = [rng.uniform(1, 6) for _ in offers]
    load = os.getloadavg()
    start = monotonic() + 0.1
    writes = []

    def update():
        for i in range(rounds):
            due = period * i + 0.05
            sleep(max(0, start + due - monotonic()))
            stamp = monotonic()
            version = writer()
            writes.append(
                dict(
                    due=due,
                    start=stamp - start,
                    end=monotonic() - start,
                    version=version,
                    load=os.getloadavg(),
                )
            )

    with ThreadPoolExecutor(max_workers=1) as pool, selectors.DefaultSelector() as selector:
        for c, session in enumerate(sessions):
            selector.register(session.process.stdout, selectors.EVENT_READ, c)
        future = pool.submit(update)
        while pending or offers:
            now = monotonic() - start
            while offers and offers[0][0] <= now:
                due, i, c, attempt = heapq.heappop(offers)
                row: dict = dict(due=due, offer=i, client=c, attempt=attempt)
                rows.append(row)
                if c in pending:
                    row.update(outcome="busy", end=now)
                    continue
                session = sessions[c]
                session.sequence += 1
                row.update(sent=monotonic() - start, rpc=session.sequence)
                session.send(request(session.sequence))
                pending[c] = row
            deadline = min((r["sent"] + 35 for r in pending.values()), default=float("inf"))
            if offers:
                deadline = min(deadline, offers[0][0])
            if not pending and not offers:
                break
            for key, _ in selector.select(max(0, start + deadline - monotonic())):
                c = key.data
                reply = json.loads(sessions[c].process.stdout.readline())
                row = pending.pop(c)
                if reply.get("id") != row["rpc"]:
                    raise ValueError("unexpected response id")
                row.update(end=monotonic() - start, outcome=classify(reply, expected), reply=reply)
                if retry and not row["attempt"] and row["outcome"] == "refused":
                    heapq.heappush(offers, (row["end"] + delays[row["offer"]], row["offer"], c, 1))
            if any(monotonic() - start - r["sent"] > 35 for r in pending.values()):
                raise TimeoutError("attachment did not answer")
        future.result(timeout=60)
        sleep(max(0, start + duration - monotonic()))
    return dict(
        pattern=pattern,
        clients=n,
        rounds=rounds,
        period=period,
        retry=retry,
        start=start,
        load=load,
        end_load=os.getloadavg(),
        writes=writes,
        rows=rows,
        summary=summarize(rows, n, duration),
    )


def cancel(sessions):
    """Cancel the leading and trailing request. Use owner events to identify their actual state."""
    for i, s in enumerate(sessions):
        if i == 1:
            sleep(0.012)
        s.sequence += 1
        s.send(request(s.sequence))
    sleep(0.01)
    for s in (sessions[0], sessions[-1]):
        s.send(
            dict(jsonrpc="2.0", method="notifications/cancelled", params={"requestId": s.sequence})
        )
    return [s.call("ping", {}) for s in (sessions[0], sessions[-1])]


def run(root, sizes, rounds, period):
    from profile_workloads import TARGET, Probe, fixture
    from remote_memory_bench import Session, memory
    from search_owner_bench import start_owner

    from mempalace_code import search_owner, storage
    from mempalace_code.mining.orchestrator import mine
    from mempalace_code.search_scope import encode_identity

    root.mkdir(mode=0o700)
    palace = str(root / "palace")
    source = root / "source"
    manifest = fixture(source, "small")
    project = source / "atlas0"
    target = project / TARGET
    expected = dict(
        wing="atlas0",
        room="general",
        text=target.read_text().strip(),
        line_range={"start": 1, "end": 3},
        source_file=str(target),
        symbol_name="glacier_surcharge",
    )
    policy = root / "policy.json"
    policy.write_text(
        json.dumps(
            dict(version=1, related_wing_groups=[["atlas0", "atlas1"]], allowed_wings=["atlas0"])
        )
    )
    with (root / "mine.log").open("w") as log, redirect_stdout(log):
        result = mine(str(project), palace, wing_override="atlas0")
    if result["files_failed"]:
        raise RuntimeError("fixture mine failed")
    prefix = (
        str(Path(__file__).with_name("search_owner_trace.py").resolve()),
        str(root / "events.jsonl"),
    )
    sock = str(root / "ipc" / "s")
    with ExitStack() as stack, Probe() as probe, (root / "runs.jsonl").open("w") as out:

        def record(kind, **data):
            print(
                json.dumps(dict(kind=kind, time=monotonic(), load_now=os.getloadavg(), **data)),
                file=out,
                flush=True,
            )

        probe.storage(storage)
        store = storage.open_store(palace, create=False)
        store.add(["decoy"], [QUERY], [dict(wing="atlas1", room="general")])
        version = 0

        def update():
            nonlocal version
            version += 1
            store.upsert(
                ["progress"],
                [f"Writer checkpoint {version}"],
                [dict(wing="atlas0", room="progress")],
            )
            return version

        update()
        record(
            "fixture",
            manifest=manifest,
            expected=expected,
            package=storage.__file__,
            rows=store.count(),
            queue=search_owner.QUEUE_SIZE,
            connections=search_owner.MAX_CONNECTIONS,
        )
        owner = start_owner(
            sys.executable,
            palace,
            sock,
            stack,
            extra_args=(*prefix, "--project-scope", "--search-scope-config", str(policy)),
        )
        sessions = []

        def attach(identity=()):
            return Session(sys.executable, palace, stack, sock, extra_args=(*prefix, *identity))

        def read(session, **fields):
            return session.call("tools/call", request(0, **fields)["params"])

        def recover():
            start = monotonic()
            response = read(sessions[0], room="progress")
            proof = dict(
                wing="atlas0", room="progress", id="progress", text=f"Writer checkpoint {version}"
            )
            record("recovery", elapsed=monotonic() - start, version=version, reply=response)
            if classify(response, proof) != "correct":
                raise ValueError("writer checkpoint absent")

        missing = attach()
        record("identity", reply=read(missing))
        missing.close()
        for size in sizes:
            while len(sessions) < size:
                sessions.append(attach(("--project-identity", encode_identity("atlas0"))))
            record(
                "ramp",
                clients=size,
                pids=[s.process.pid for s in sessions],
                denied=read(sessions[0], wing="atlas1"),
            )
            warm = read(sessions[0])
            record("warm", reply=warm)
            if classify(warm, expected) != "correct":
                raise ValueError("warm search failed")
            recover()
            for pattern in PATTERNS:
                window = run_window(sessions, expected, update, pattern, rounds, period)
                record("window", **window)
                recover()
            if size == 50:
                record(
                    "window",
                    **run_window(sessions, expected, update, "synchronized", 1, period, True),
                )
                recover()
            record(
                "memory",
                clients=size,
                owner=memory(owner.pid),
                attachments=[memory(s.process.pid) for s in sessions],
                writer=probe.data(),
            )
            if len(sessions) >= 2:
                start = monotonic()
                pings = cancel([sessions[0], sessions[1]])
                record("cancel", start=start, pings=pings)
                recover()
                record("reuse", reply=read(sessions[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--sizes", type=int, nargs="+", default=[8, 24, 50])
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--period", type=float, default=4)
    args = parser.parse_args()
    if (
        args.sizes != sorted(set(args.sizes))
        or not 1 <= min(args.sizes) <= max(args.sizes) <= 50
        or args.rounds < 1
        or not 1 <= args.period <= 60
    ):
        parser.error("use increasing sizes in 1..50, positive rounds and period in 1..60")
    if os.environ.get("HF_HUB_OFFLINE") != "1":
        parser.error("fetch the model first and set HF_HUB_OFFLINE=1")
    run(args.root.absolute(), args.sizes, args.rounds, args.period)


if __name__ == "__main__":
    main()
