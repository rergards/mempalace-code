"""Regenerate synthetic sources and verify their pre-search labels and split."""

import hashlib
import json
import random
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEED = 713
PARTS = ("development", "holdout")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(data) -> bytes:
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()


def expand(spec):
    """Return current allowed files, including reproducible near-duplicate distractions."""
    files = spec["files"].copy()
    phrase, count = spec["noise"]
    numbers = list(range(count))
    random.Random(SEED).shuffle(numbers)
    for i, number in enumerate(numbers):
        files[f"notices/{spec['wing']}_{i:03}.md"] = f"{phrase} {number}\n"
    return files


def labels(spec, files):
    """Resolve authored whole-line quotations to unique inclusive line spans."""
    result = {}
    for key, group, query, retry, quotes in spec["questions"]:
        if key in result or not query or not retry:
            raise ValueError(key)
        expected = {}
        for path, quote in quotes.items():
            lines = files[path].splitlines()
            target = quote.splitlines()
            starts = [i + 1 for i in range(len(lines)) if lines[i : i + len(target)] == target]
            if len(starts) != 1:
                raise ValueError(f"{key}: missing or ambiguous evidence")
            expected[path] = dict(
                start=starts[0],
                end=starts[0] + len(target) - 1,
                sha256=digest(files[path].encode()),
            )
        matches = {p for p, text in files.items() if query in text}
        if (group == "identifier" and (len(expected) != 1 or matches != set(expected))) or (
            not expected and (group != "negative" or matches)
        ):
            raise ValueError(f"{key}: invalid literal truth")
        result[key] = dict(wing=spec["wing"], slice=group, expected=expected)
    return result


def identities(spec, files):
    """Check queries, source paths, content and anchors across splits, including old states."""
    values = [spec["wing"], spec["other"]]
    for group in (files, spec["foreign"], spec["before"]):
        values.extend(group)
        values.extend(group.values())
    for key, _, query, retry, quotes in spec["questions"]:
        values.extend([key, query, retry, *quotes.values()])
    return {unicodedata.normalize("NFKC", " ".join(v.split())).casefold() for v in values}


def verify(root=ROOT, *, freeze=False, development=False):
    """Check the manifest in memory. Explicit initial creation never replaces a freeze."""
    manifest = {"seed": SEED}
    seen = set()
    sets = {}
    artifacts = {}
    if development:
        if freeze:
            raise ValueError("freezing requires both splits")
        # Keep the shared manifest intact without opening the blind split.
        manifest["holdout"] = json.loads((root / "manifest.json").read_bytes())["holdout"]
    for part in ("development",) if development else PARTS:
        folder = root / part
        raw = (folder / "cases.json").read_bytes()
        spec = json.loads(raw)
        files = expand(spec)
        for name in [spec["wing"], spec["other"], *files, *spec["foreign"], *spec["before"]]:
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("unsafe fixture path")
        ids = identities(spec, files)
        if seen & ids:
            raise ValueError("overlapping splits")
        seen.update(ids)
        truth = labels(spec, files)
        artifacts[folder / "labels.json"] = encode(truth)
        sources = {spec["wing"]: files, spec["other"]: spec["foreign"], "before": spec["before"]}
        manifest[part] = dict(
            cases=digest(raw), fixture=digest(encode(sources)), labels=digest(encode(truth))
        )
        sets[part] = spec, files, truth
    artifacts[root / "manifest.json"] = encode(manifest)
    for path, content in artifacts.items():
        if freeze:
            with path.open("xb") as f:
                f.write(content)
        elif content != path.read_bytes():
            raise ValueError(f"freeze mismatch: {path.name}")
    return sets


if __name__ == "__main__":
    verify(freeze=sys.argv[1:] == ["--freeze"])
    print((ROOT / "manifest.json").read_text())
