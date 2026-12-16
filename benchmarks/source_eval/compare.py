"""Compare matched raw reports without netting away individual regressions."""

import json
import sys
from pathlib import Path

from .score import changes, summarize


def paired(old, new, *, ranks=False):
    def value(x):
        if ranks:
            return 1 / x if x else 0
        return x

    delta = dict(lost={}, gained={})
    for key in sorted(old):
        a, b = old[key], new[key]
        if a == b:
            continue
        worse = value(b) < value(a)
        delta["lost" if worse else "gained"][key] = [a, b]
    return delta


def by_slice(rows, groups):
    return {
        group: summarize([row for key, row in rows.items() if group in ("all", groups[key])])
        for group in ["all", *sorted(set(groups.values()))]
    }


def unsafe(report, mode):
    if "clients" in report:
        return {key for key, row in report["clients"][mode].items() if row["unsafe"]}
    return set(report["totals"][mode]["unsafe"])


def flags(old, new):
    return dict(added=sorted(new - old), resolved=sorted(old - new), remaining=sorted(new))


def compare(before, after):
    """Expose quality, safety and task changes. Performance needs matched replicates."""
    if "development" in before and after["meta"].get("development") is True:
        # The two references share instrument pins, but were mined independently.
        dev = before["development"]
        before = dev | {"meta": before["meta"] | {"inventory": dev["inventory"]}}
    for key in (
        "manifest",
        "inventory",
        "lock",
        "model",
        "onnx",
        "tokenizer",
        "arch",
        "os",
        "python",
        "harness",
        "transport",
    ):
        if before["meta"][key] != after["meta"][key]:
            raise ValueError(f"unmatched {key}")
    if before["groups"] != after["groups"]:
        raise ValueError("unmatched question set")
    result = {}
    for surface in ("cli", "mcp"):
        a, b = before["rows"][surface], after["rows"][surface]
        result[surface] = changes(a, b)
        old_stats, new_stats = by_slice(a, before["groups"]), by_slice(b, after["groups"])
        for measure in ("source", "evidence"):
            result[surface][measure + "_rank"] = paired(
                {k: r[measure] for k, r in a.items()},
                {k: r[measure] for k, r in b.items()},
                ranks=True,
            )
            metric = measure + "_mrr"
            result[surface][metric] = paired(
                {k: s[metric] for k, s in old_stats.items()},
                {k: s[metric] for k, s in new_stats.items()},
            )
        for flag in ("wrong", "confident_miss", "leak", "stale", "invalid"):
            old = {k for k, row in a.items() if row[flag]}
            new = {k for k, row in b.items() if row[flag]}
            result[surface][flag] = flags(old, new)
        result[surface]["identifier_misses"] = [
            k
            for k, r in b.items()
            if after["groups"][k] == "identifier" and (r["evidence"] or 6) > 3
        ]
    for mode, old in before["totals"].items():
        a, b = set(old["failed"]), set(after["totals"][mode]["failed"])
        prior, current = unsafe(before, mode), unsafe(after, mode)
        result[mode] = dict(
            lost=sorted((b - a) | (current - prior)),
            gained=sorted(a - b - current),
            unsafe=flags(prior, current),
        )
    result["incident_limit_50"] = after["diagnostics"]["incident"]
    return result


if __name__ == "__main__":
    _, first, second = sys.argv
    print(
        json.dumps(
            compare(json.loads(Path(first).read_bytes()), json.loads(Path(second).read_bytes())),
            indent=2,
        )
    )
