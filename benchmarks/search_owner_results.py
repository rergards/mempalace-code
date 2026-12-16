"""Reconcile search_owner_load.py evidence. Run with the same private directory."""

import argparse
import json
from collections import defaultdict, deque
from collections.abc import Iterator
from math import ceil
from pathlib import Path
from statistics import median


def percentiles(seconds):
    """Median and nearest-rank p95 in ms, absent for an empty population."""
    values = sorted(x * 1000 for x in seconds)
    if not values:
        return None
    return [median(values), values[ceil(0.95 * len(values)) - 1]]


def reconcile(window, pids, events) -> Iterator[dict]:
    """Match attempts by process, time interval and wire UUID. Fail on silent replay."""
    wire = defaultdict(deque)
    index = defaultdict(dict)
    for e in events:
        if not window["start"] <= e["time"] <= window["time"] or "uid" not in e:
            continue
        uid, kind = e["uid"], e["event"]
        if kind in index[uid]:
            raise ValueError(f"duplicate {kind}")
        index[uid][kind] = e
        if kind == "forward":
            wire[e["pid"]].append(uid)

    for row in window["rows"]:
        if row["outcome"] == "busy":
            continue
        attempts = wire[pids[row["client"]]]
        if not attempts:
            raise ValueError("missing attachment trace")
        uid = attempts.popleft()
        trace = index.pop(uid)
        sent = window["start"] + row["sent"]
        end = window["start"] + row["end"]
        if not all(sent <= event["time"] <= end for event in trace.values()):
            raise ValueError("wire attempt outside request")
        if row["outcome"] == "refused":
            if "enqueue" not in trace:
                reason = "before_enqueue"
            elif not trace["enqueue"]["accepted"]:
                reason = "queue_full"
            else:
                reason = "after_admission"
            yield dict(row, uid=uid, refusal=reason)
        elif row["outcome"] == "correct":
            if not trace["enqueue"]["accepted"] or trace["finish"]["code"] is not None:
                raise ValueError("success without owner execution")
            start = trace["start"]["at"]
            yield dict(
                row,
                uid=uid,
                queue=start - trace["enqueue"]["at"],
                service=trace["finish"]["time"] - start,
                embed=trace["finish"]["embed"],
                cpu=trace["finish"]["cpu"],
            )
        else:
            raise ValueError("unexpected reply")
    if index:
        raise ValueError("unmatched owner traffic")


def verify_owner(events):
    """Require the shared model, bounded admission, serialization and exact scope."""
    active = None
    stores = set()
    scope = {"wing": {"$in": ["atlas0"]}}
    clients = set()
    for e in events:
        kind = e["event"]
        if kind == "launch" and not e["server"]:
            clients.add(e["pid"])
        if kind == "exit":
            clients.remove(e["pid"])
            if e["models"]:
                raise ValueError("model library loaded by attachment")
        if kind == "enqueue" and (e["capacity"] != 16 or e["waiting"] > 16):
            raise ValueError("admission bound exceeded")
        if kind == "start":
            if active is not None:
                raise ValueError("overlapping executions")
            active = e["uid"]
        if kind == "predicate":
            stores.add(e["store"])
            if active is None or e["where"] not in (scope, {"$and": [scope, {"room": "progress"}]}):
                raise ValueError("unexpected search scope")
        if kind == "finish":
            if active != e["uid"]:
                raise ValueError("unmatched execution")
            active = None
    (shutdown,) = [e for e in events if e["event"] == "shutdown"]
    if not 1 <= shutdown["peak_admitted"] <= 32:
        raise ValueError("connection admission bound exceeded")
    counts = shutdown["counts"]
    if active or clients or len(stores) != 1 or counts["model"] != 1 or counts["db"] != 1:
        raise ValueError("missing shutdown or unexpected store/model count")


def report(root):
    """Print first-attempt distributions. A separate retry wave has its own totals."""
    events = [json.loads(line) for line in (root / "events.jsonl").read_text().splitlines()]
    verify_owner(events)
    pids = []
    for line in (root / "runs.jsonl").read_text().splitlines():
        w = json.loads(line)
        if w["kind"] == "ramp":
            pids = w["pids"]
        if w["kind"] != "window":
            continue
        attempts = list(reconcile(w, pids, events))
        first = [r for r in attempts if not r["attempt"]]
        served = [r for r in first if r["outcome"] == "correct"]
        retries = [r for r in attempts if r["attempt"]]
        yield dict(
            pattern=w["pattern"],
            clients=w["clients"],
            retry_wave=w["retry"],
            load=w["load"],
            **w["summary"],
            queue_ms=percentiles(r["queue"] for r in served),
            service_ms=percentiles(r["service"] for r in served),
            served_ms=percentiles(r["end"] - r["sent"] for r in served),
            write_ms=percentiles(r["end"] - r["start"] for r in w["writes"]),
            retry_attempts=len(retries),
            retry_correct=sum(r["outcome"] == "correct" for r in retries),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    for summary in report(parser.parse_args().root):
        print(json.dumps(summary))
