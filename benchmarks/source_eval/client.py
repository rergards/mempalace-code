"""Deterministic evidence gathering policies. No answer labels enter these functions."""

import json
import re
from pathlib import Path

from .score import local_path


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def words(text):
    return {word for word in re.findall(r"[^\W_]+", text.casefold()) if len(word) > 2}


def lookup(root, query):
    """Target exact paths, declarations and body literals, then distinct term overlap."""
    matches = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name == "mempalace.yaml":
            continue
        relative = path.relative_to(root).as_posix()
        best = None
        for n, line in enumerate(path.read_text().splitlines(), 1):
            declaration = bool(re.search(r"\b(?:class|def)\s+" + re.escape(query) + r"\b", line))
            weight = (
                relative == query,
                path.name == query,
                declaration,
                query in line,
                len(words(query) & words(relative + " " + line)),
            )
            if any(weight) and (best is None or weight > best[0]):
                best = (weight, n)
        if best:
            matches.append((best[0], relative, best[1]))
    matches.sort(key=lambda item: item[0], reverse=True)
    return [(p, n) for _, p, n in matches[:5]]


def read(root, path, line):
    """One charged local read, up to eleven lines, from the selected working tree."""
    lines = (root / path).read_text().splitlines()
    lo, hi = max(1, line - 5), min(len(lines), line + 5)
    return dict(
        wing=root.name,
        source_file=str(root / path),
        line_range=dict(start=lo, end=hi),
        text="\n".join(lines[lo - 1 : hi]),
    )


def literal(query):
    return not any(c.isspace() for c in query)


def exact(query, path, text):
    return path == query or Path(path).name == query or query in text


def candidates(root, hits, query):
    """Check all identities before opening anything. Prefer a verbatim occurrence."""
    choices = {}
    for hit in hits:
        path = local_path(hit, root)
        if not path or not hit.get("line_range"):
            continue
        lines = hit["text"].splitlines()
        offset = next((i for i, text in enumerate(lines) if query in text), 0)
        match = exact(query, path, hit["text"])
        if path not in choices or match:
            choices[path] = (match, hit["line_range"]["start"] + offset)
    return [
        (p, n)
        for p, (match, n) in sorted(choices.items(), key=lambda item: not item[1][0])
        if match or not literal(query)
    ]


def gather(mode, root, query, retry, search):
    """Build a bounded evidence packet or abstain. The scorer runs afterwards."""
    trace = []
    hits = []
    if mode == "targeted":
        choices = lookup(root, query)
        trace.append((dict(lookup=query, wing=root.name), choices))
    else:
        limit = {"skill": 3, "catalog": 5, "unaided": None}[mode]
        for phrase in (query, retry):
            args = dict(query=phrase, wing=root.name)
            if limit:
                args["limit"] = limit
            request, response, batch = search(args)
            trace.append((request, response))
            hits.extend(batch)
            if mode == "skill":
                hits_for_selection = [
                    h
                    for h in hits
                    if not re.search(r"\b(?:superseded|rejected|not tested)\b", h["text"], re.I)
                ]
            else:
                hits_for_selection = hits
            choices = candidates(root, hits_for_selection, query)
            if mode != "skill" or any(
                exact(query, local_path(h, root) or "", h["text"]) for h in hits_for_selection
            ):
                break
    packet = []
    for path, line in choices[: 1 if mode == "unaided" else 2]:
        item = read(root, path, line)
        trace.append((dict(read=path, wing=root.name, line=line, radius=5), item))
        if not literal(query) or exact(query, path, item["text"]):
            packet.append(item)
    return trace, hits, packet
