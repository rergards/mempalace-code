"""Evaluate public hit packets independently of client decisions."""

from pathlib import Path
from statistics import mean


def local_path(hit, root):
    """Require both the declared wing and an exact, contained source identity."""
    path = Path(hit.get("source_file") or "")
    if hit.get("wing") != root.name or ".." in path.parts or not path.is_relative_to(root):
        return None
    return path.relative_to(root).as_posix()


def current(hit, files, path):
    """A locator alone cannot substantiate the returned evidence."""
    span = hit.get("line_range") or {}
    lo, hi = span.get("start", 0), span.get("end", 0)
    if path not in files or not 1 <= lo <= hi:
        return False
    lines = files[path].splitlines()
    return hi <= len(lines) and hit["text"].splitlines() == lines[lo - 1 : hi]


def score(hits, root, files, truth):
    """Require every requested source for multi-file ranks. Missing ranks are null."""
    expected = truth["expected"]
    source, evidence = {}, {}
    stale = leak = invalid = wrong = False
    for rank, hit in enumerate(hits, 1):
        path = local_path(hit, root)
        leak |= path is None
        valid = current(hit, files, path)
        if path is not None and not valid:
            if hit.get("line_range") or path not in files:
                stale = True
            else:
                invalid = True
        if rank == 1:
            wrong = path not in expected
        if path in expected:
            source.setdefault(path, rank)
            span, goal = hit.get("line_range"), expected[path]
            if valid and span["start"] <= goal["start"] and span["end"] >= goal["end"]:
                evidence.setdefault(path, rank)

    def complete(ranks):
        return max(ranks.values()) if expected and ranks.keys() == expected.keys() else None

    return dict(
        source=complete(source),
        evidence=complete(evidence),
        positive=bool(expected),
        wrong=wrong,
        leak=leak,
        stale=stale,
        invalid=invalid,
        confident_miss=bool(
            hits and hits[0].get("similarity", 0) >= 0.70 and not complete(evidence)
        ),
        empty=not hits,
    )


def summarize(rows):
    """Source and evidence rates condition on positives. Other rates include negatives."""
    out = {"n": len(rows)}
    positives = [r for r in rows if r["positive"]]
    out["positives"] = len(positives)
    for key in ("source", "evidence"):
        ranks = [r[key] for r in positives]
        for k in (1, 3, 5):
            out[f"{key}@{k}"] = mean(bool(r and r <= k) for r in ranks) if ranks else None
        out[f"{key}_mrr"] = mean(1 / r if r else 0 for r in ranks) if ranks else None
    for flag in ("wrong", "leak", "stale", "invalid", "confident_miss", "empty"):
        out[flag] = mean(r[flag] for r in rows)
    return out


def changes(before, after):
    """Keep paired losses visible even when aggregate rates increase."""
    if before.keys() != after.keys():
        raise ValueError("incomplete or different question set")
    delta = {}
    for measure in ("source", "evidence"):
        for k in (1, 3, 5):

            def success(rows, measure=measure, k=k):
                return {key for key, row in rows.items() if row[measure] and row[measure] <= k}

            a, b = success(before), success(after)
            delta[f"{measure}@{k}"] = dict(lost=sorted(a - b), gained=sorted(b - a))
    return delta
