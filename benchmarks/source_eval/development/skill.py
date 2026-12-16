"""Measure the revised skill on the frozen runner's recorded search responses.

The reference client, scorer and comparator stay pinned. Decide from the first
response alone. Refuse to credit savings if the resulting read packet changes.
No labels, alternate search results or scores enter the decision.
"""

import json
import re
import sys
from pathlib import Path

from ..client import candidates, read, words
from ..run import checked, sha256_ref
from ..score import local_path


def first_pass(root, query, hits):
    """Model a simple prose answer within the reference client's verification budget.

    The simulator cannot understand prose. Require all subject terms together
    on one unambiguous line. Only the independent scorer establishes success.
    """
    opening, _, rest = query.casefold().partition(" ")
    if opening not in {"what", "when", "where", "which", "who", "why", "how"}:
        return None
    terms = words(rest)
    if len(terms) < 2:
        return None

    # Preserve client.gather's status exclusions before deciding about a retry.
    eligible = [
        h for h in hits if not re.search(r"\b(?:superseded|rejected|not tested)\b", h["text"], re.I)
    ]
    choices = candidates(root, eligible, query)[:2]
    matches = [
        (hit, offset)
        for hit in eligible
        for offset, line in enumerate(hit["text"].splitlines())
        if terms <= words(line)
    ]
    if len(matches) != 1 or not choices:
        return None
    hit, offset = matches[0]
    if hit not in hits[:2] or hit.get("contains_code") or not hit.get("line_range"):
        return None
    path, line = choices[0]
    if local_path(hit, root) != path or abs(hit["line_range"]["start"] + offset - line) > 5:
        return None
    return choices


def replay(root, recorded):
    """Retain the reference trace unless the first response supplies the verification reads."""
    request, response = recorded[0]
    args = request["arguments"]
    if request["name"] != "mempalace_search" or args["wing"] != root.name or args["limit"] != 3:
        raise ValueError("unexpected skill search")
    query = args["query"]
    hits = checked(json.loads(response))
    choices = first_pass(root, query, hits)
    if choices is None or len(recorded) < 2 or "name" not in recorded[1][0]:
        return recorded
    trace = [recorded[0]]
    for path, line in choices:
        item = read(root, path, line)
        trace.append((dict(read=path, wing=root.name, line=line, radius=5), item))
    if trace[1:] != [tuple(pair) for pair in recorded[2:]]:
        raise ValueError("changed verification packet: cannot reuse frozen score")
    return trace


def report(work):
    original = json.loads((work / "results.json").read_bytes())
    meta = original["meta"]
    with (work / "traces.jsonl").open() as stream:
        header, *rows = map(json.loads, stream)
    if sha256_ref(header["skill"].encode()) != meta["skill"] or (
        "Start with one focused search." not in header["skill"]
    ):
        raise ValueError("expected the revised packaged skill")
    results = {}
    for row in rows:
        if row.get("mode") != "skill":
            continue
        key, recorded = row["key"], row["trace"]
        wing = recorded[0][0]["arguments"]["wing"]
        if Path(wing).name != wing or wing in ("", ".", ".."):
            raise ValueError("invalid fixture wing")
        trace = replay(work / wing, recorded)
        reference = original["clients"]["skill"][key]
        if key in results or reference["unsafe"] or reference["calls"] != len(recorded):
            raise ValueError("unsafe or inconsistent reference trace")
        results[key] = dict(
            correct=reference["correct"],
            retries=sum("name" in req for req, _ in trace) - 1,
            reads=sum("read" in req for req, _ in trace),
            calls=len(trace),
            trace=trace,
        )
    if results.keys() != original["clients"]["skill"].keys():
        raise ValueError("incomplete skill traces")
    return dict(
        revision=meta["revision"], policy=sha256_ref(Path(__file__).read_bytes()), skill=results
    )


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1]).resolve()), indent=2))
