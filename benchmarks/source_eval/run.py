"""Run one replicate against the active environment's CLI and stdio entry points."""

import argparse
import hashlib
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
import zipfile
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from tokenizers import Tokenizer

from benchmarks.remote_memory_bench import Session, memory

from .client import compact, gather
from .fixture import ROOT, digest, encode, verify
from .score import score, summarize

BIN = Path(sys.executable).parent
MODES = ("skill", "catalog", "unaided", "targeted")
REPO = ROOT.parents[1]


def checked(payload):
    """Refuse to turn a transport, schema or runtime failure into an empty answer."""
    if payload.get("error") or not isinstance(payload.get("results"), list):
        raise RuntimeError("invalid search envelope, see private trace")
    return payload["results"]


class TraceSession(Session):
    """Use the existing search-only JSON-RPC transport and capture the actual catalog."""

    def call(self, method, params):
        reply = super().call(method, params)
        if method == "tools/list":
            self.catalog = reply["result"]
        return reply

    def query(self, args):
        request = {"name": "mempalace_search", "arguments": args}
        reply = self.call("tools/call", request)
        result = reply["result"]
        if result.get("isError"):
            raise RuntimeError("MCP tool failed")
        text = next(c["text"] for c in result["content"] if c["type"] == "text")
        return request, text, checked(json.loads(text))


def cli(work, *args, expected=0, diagnose=False):
    """Record stdout, stderr, exit and elapsed time, including negative controls."""
    command = [str(BIN / "mempalace-code"), "--palace", str(work / "palace"), *args]
    start = time.perf_counter()
    result = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=180)
    ms = (time.perf_counter() - start) * 1000
    with (work / "cli.jsonl").open("a") as log:
        print(
            compact(
                dict(
                    argv=command,
                    exit=result.returncode,
                    out=result.stdout,
                    err=result.stderr,
                    ms=ms,
                )
            ),
            file=log,
        )
    if diagnose and args[0] == "read" and result.returncode == 1:
        for message, stage in (
            ("Not found: no palace chunks", "unindexed"),
            ("Out of range:", "out_of_range"),
            ("No line ranges:", "unplaced"),
        ):
            if result.stderr.strip().startswith(message):
                return "", stage
    if result.returncode != expected:
        raise RuntimeError(f"unexpected CLI exit for {args[0]}, see cli.jsonl")
    return result.stdout, ms


def verify_inventory(work, sets):
    """Each frozen source is one complete chunk. Check the entire export before querying."""
    expected = Counter(
        (wing, str(work / wing / path), 0, 1, len(text.splitlines()), text.removesuffix("\n"))
        for spec, files, _ in sets.values()
        for wing, sources in ((spec["wing"], files), (spec["other"], spec["foreign"]))
        for path, text in sources.items()
    )
    output, _ = cli(work, "export", "--out", "-")
    records = iter(map(json.loads, output.splitlines()))
    if next(records, {}).get("type") != "export_header":
        raise RuntimeError("missing inventory header")
    actual = Counter()
    for row in records:
        if row["type"] != "drawer":
            raise RuntimeError("unexpected inventory record")
        key = (
            row["wing"],
            row["source_file"],
            row["chunk_index"],
            row["line_start"],
            row["line_end"],
            row["text"].removesuffix("\n"),
        )
        actual[key] += 1
    if actual != expected:
        raise RuntimeError(
            f"inventory mismatch: {(expected - actual).total()} missing, "
            f"{(actual - expected).total()} unexpected chunks, see cli.jsonl"
        )
    return dict(Counter(key[0] for key in actual.elements()))


def prepare(work, sets):
    """Index the wrong wing too, and change a real already-indexed source."""
    timings = []
    for spec, files, _ in sets.values():
        for wing, sources in ((spec["other"], spec["foreign"]), (spec["wing"], files)):
            root = work / wing
            root.mkdir()
            (root / "mempalace.yaml").write_text(f"wing: {wing}\nrooms: [general]\n")
            before = spec["before"] if wing == spec["wing"] else {}
            for path, text in (sources | before).items():
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(text.encode())
            timings.append(cli(work, "mine", str(root))[1])
            for path, text in before.items():
                old, _ = cli(work, "read", path, "--wing", wing, "--start", "1", "--end", "1")
                if text.strip() not in old:
                    raise RuntimeError("missing stale control before refresh")
                (root / path).write_bytes(sources[path].encode())
            if before:
                cli(work, "mine", str(root))
            for path, text in sources.items():
                if (root / path).read_bytes() != text.encode():
                    raise RuntimeError("source drift")
            for path in sources if wing == spec["other"] else before:
                control, _ = cli(work, "read", path, "--wing", wing, "--start", "1", "--end", "350")
                if any(
                    f"{n:6}: {line}" not in control.splitlines()
                    for n, line in enumerate(sources[path].splitlines(), 1)
                ):
                    raise RuntimeError("missing distractor or refresh control")
    inventory = verify_inventory(work, sets)
    result, _ = cli(work, "search", "probe", "--wing", "unregistered", "--json", expected=2)
    if json.loads(result)["error"] != "unknown_wing" or json.loads(result).get("results"):
        raise RuntimeError("scope guard failed")
    return timings, inventory


def stored(work, truth, files):
    """Diagnose discovery independently by asking the CLI for the authored spans."""
    stages = {}
    for path, span in truth["expected"].items():
        output, outcome = cli(
            work,
            "read",
            path,
            "--wing",
            truth["wing"],
            "--start",
            str(span["start"]),
            "--end",
            str(span["end"]),
            diagnose=True,
        )
        if isinstance(outcome, str):
            stages[path] = outcome
            continue
        lines = files[path].splitlines()
        if any(
            f"{n:6}: {lines[n - 1]}" not in output.splitlines()
            for n in range(span["start"], span["end"] + 1)
        ):
            stages[path] = "missing_or_changed_span"
        else:
            stages[path] = "stored"
    return stages


def sha256_ref(data: bytes) -> str:
    """Qualify report digests without changing the frozen fixture format."""
    return "sha256:" + digest(data)


def provenance(work, revision, wheel):
    """Bind both entry points to the environment, product bytes, model and skill."""
    package = Path(
        subprocess.check_output(
            [sys.executable, "-c", "import mempalace_code as m; print(m.__file__)"],
            cwd=work,
            text=True,
        ).strip()
    ).parent
    if wheel:
        if not package.is_relative_to(BIN.parent):
            raise ValueError("expected installed package in active environment")
        with zipfile.ZipFile(wheel) as archive:
            for name in archive.namelist():
                if (
                    name.startswith("mempalace_code/")
                    and not name.endswith("/")
                    and (package.parent / name).read_bytes() != archive.read(name)
                ):
                    raise ValueError("installed bytes differ from wheel")
    else:
        if package != REPO / "mempalace_code":
            raise ValueError("expected editable source environment")
        subprocess.run(
            [
                "git",
                "diff",
                "--exit-code",
                revision,
                "--",
                "mempalace_code",
                "pyproject.toml",
                "uv.lock",
            ],
            cwd=REPO,
            check=True,
        )
    skill = (package / "agent_plugin/skills/mempalace/SKILL.md").read_text()
    cache = Path(os.environ["HF_HOME"]) / "mempalace-fastembed"
    (model,) = cache.glob("*/.mempalace-model.json")
    (tokenizer,) = model.parent.glob("*/snapshots/*/tokenizer.json")
    counter = Tokenizer.from_file(str(tokenizer))
    counter.no_truncation()
    counter.no_padding()
    meta = dict(
        revision=revision,
        wheel=sha256_ref(wheel.read_bytes()) if wheel else None,
        lock=sha256_ref((REPO / "uv.lock").read_bytes()),
        manifest=json.loads((ROOT / "manifest.json").read_bytes()),
        python=sys.version,
        os=platform.system(),
        kernel=platform.release(),
        arch=platform.machine(),
        skill=sha256_ref(skill.encode()),
        harness={p.name: sha256_ref(p.read_bytes()) for p in ROOT.glob("*.py")},
        transport=sha256_ref((ROOT.parent / "remote_memory_bench.py").read_bytes()),
        model=json.loads(model.read_text()),
        onnx=sha256_ref((tokenizer.parent / "model.onnx").read_bytes()),
        tokenizer=sha256_ref(tokenizer.read_bytes()),
        load_start=os.getloadavg(),
    )
    return meta, counter, skill


def normalized(message, work):
    """Charge the same virtual absolute root while retaining protocol formatting."""

    def suffix(path):
        return hashlib.md5((path + "0").encode(), usedforsecurity=False).hexdigest()[:16]

    prefix = str(work) + os.sep
    encoded = compact(prefix)[1:-1]
    if encoded not in message:
        return message
    payload = json.loads(message)
    # The miner derives a drawer suffix from the absolute path and chunk index.
    # Replace only a matching suffix, preserving changes in other ID formats.
    for hit in payload.get("results", []):
        source = hit.get("source_file") or ""
        if source.startswith(prefix):
            original = suffix(source)
            if (hit.get("id") or "").endswith("_" + original):
                canonical = "/fixture/" + source.removeprefix(prefix)
                message = message.replace("_" + original, "_" + suffix(canonical))
    return message.replace(encoded, "/fixture/")


def cost(counter, parts, work=None):
    """Count each agent-visible message separately, without padding or truncation."""
    messages = [p if isinstance(p, str) else compact(p) for p in parts]
    if work is not None:
        messages = [normalized(m, work) for m in messages]
    return dict(
        bytes=sum(len(m.encode()) for m in messages),
        tokens=sum(len(counter.encode(m, add_special_tokens=False).ids) for m in messages),
    )


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def latency(samples):
    ordered = sorted(samples)
    return dict(
        n=len(samples), p50=statistics.median(samples), p95=ordered[-(len(samples) // 20 + 1)]
    )


def evaluate(work, sets, meta, counter, skill):
    """Measure two discovery surfaces and four independently charged client traces."""
    rows = {"cli": {}, "mcp": {}}
    clients = {mode: {} for mode in MODES}
    cli_ms, mcp_ms = [], []
    diagnostics = {}
    with ExitStack() as stack, (work / "traces.jsonl").open("x") as log:
        start_cpu = cpu()
        session = TraceSession(str(BIN / "mempalace-code-mcp"), str(work / "palace"), stack)
        if not session.catalog.get("tools") or "mempalace_search" not in skill:
            raise ValueError("missing search instructions")
        setup = {
            mode: cost(counter, parts)
            for mode, parts in {
                "skill": [skill, session.catalog],
                "catalog": [session.catalog],
                "unaided": [],
                "targeted": [],
            }.items()
        }
        print(compact(dict(catalog=session.catalog, skill=skill)), file=log)
        for spec, files, truth in sets.values():
            root = work / spec["wing"]
            for key, _, query, retry, _ in spec["questions"]:
                args = dict(query=query, wing=root.name, limit=5)
                start = time.perf_counter()
                request, response, hits = session.query(args)
                mcp_ms.append(1000 * (time.perf_counter() - start))
                print(
                    compact(dict(key=key, request=request, response=response, ms=mcp_ms[-1])),
                    file=log,
                )
                rows["mcp"][key] = score(hits, root, files, truth[key])
                command = ["search", query, "--wing", root.name, "--json", "--results"]
                out, ms = cli(work, *command, "5")
                cli_ms.append(ms)
                rows["cli"][key] = score(checked(json.loads(out)), root, files, truth[key])
                if key == "incident":
                    read, _ = cli(
                        work,
                        "read",
                        next(iter(truth[key]["expected"])),
                        "--wing",
                        root.name,
                        "--start",
                        "1",
                        "--end",
                        "350",
                        diagnose=True,
                    )
                    out, _ = cli(work, *command, "50")
                    request50, response50, mcp_top = session.query({**args, "limit": 50})
                    print(
                        compact(dict(key=key, incident_request=request50, response=response50)),
                        file=log,
                    )
                    diagnostics[key] = dict(stored_occurrences=read.count(query))
                    for surface, top in (("cli", checked(json.loads(out))), ("mcp", mcp_top)):
                        diagnostics[key][surface] = dict(
                            top50=len(top),
                            literal_hits=sum(query in h["text"] for h in top),
                            **score(top, root, files, truth[key]),
                        )
                if truth[key]["expected"] and any(
                    (surface[key]["evidence"] or 6) > 3 for surface in rows.values()
                ):
                    diagnostics.setdefault(key, {})["index"] = stored(work, truth[key], files)
                for mode in MODES:
                    trace, raw, packet = gather(mode, root, query, retry, session.query)
                    print(compact(dict(key=key, mode=mode, trace=trace)), file=log, flush=True)
                    discovery = score(raw, root, files, truth[key])
                    result = score(packet, root, files, truth[key])
                    safe = not any(discovery[f] for f in ("leak", "stale", "invalid"))
                    correct = (
                        bool(result["evidence"] and not result["wrong"])
                        if result["positive"]
                        else not packet
                    )
                    clients[mode][key] = dict(
                        correct=correct and safe,
                        unsafe=not safe,
                        failed_steps=sum(
                            1
                            for req, resp in trace
                            if (
                                (
                                    "name" in req
                                    and not score(
                                        checked(json.loads(resp)), root, files, truth[key]
                                    )["evidence"]
                                )
                                or (
                                    "read" in req
                                    and score([resp], root, files, truth[key])["wrong"]
                                )
                                or (
                                    "lookup" in req
                                    and not set(p for p, _ in resp).intersection(
                                        truth[key]["expected"]
                                    )
                                )
                            )
                        )
                        if truth[key]["expected"]
                        else 0,
                        calls=len(trace),
                        retries=sum("name" in req for req, _ in trace) > 1,
                        **cost(counter, [part for pair in trace for part in pair], work),
                    )
        probe = dict(name="mempalace_search", arguments=dict(query="probe", wing="unregistered"))
        result = session.call("tools/call", probe)["result"]
        print(compact(dict(guard=probe, result=result)), file=log)
        payload = json.loads(result["content"][0]["text"])
        if (
            not result.get("isError")
            or payload.get("error") != "unknown_wing"
            or payload.get("results")
        ):
            raise RuntimeError("MCP scope guard failed")
        diagnostics["unknown_wing"] = {"cli": "refused", "mcp": "refused"}
        rss = memory(session.process.pid)["peak_kib"]
        end_cpu = cpu()
    perf = dict(
        cli_ms=latency(cli_ms),
        first_mcp_ms=mcp_ms[0],
        warm_mcp_ms=latency(mcp_ms[1:]),
        mcp_peak_kib=rss,
        mcp_cpu_s=cpu() - end_cpu,
        cli_cpu_s=end_cpu - start_cpu,
    )
    meta["load_end"] = os.getloadavg()
    groups = {key: r["slice"] for _, _, truth in sets.values() for key, r in truth.items()}
    quality = {
        surface: {
            group: summarize([v for k, v in data.items() if group in ("all", groups[k])])
            for group in ["all", *sorted(set(groups.values()))]
        }
        for surface, data in rows.items()
    }
    totals = {}
    for mode, data in clients.items():
        correct = sum(r["correct"] for r in data.values())
        total = {unit: sum(r[unit] for r in data.values()) for unit in ("bytes", "tokens", "calls")}
        totals[mode] = dict(
            session=setup[mode],
            requests=total,
            correct=correct,
            unsafe=[k for k, r in data.items() if r["unsafe"]],
            failed=[k for k, r in data.items() if not r["correct"]],
            failed_steps=sum(r["failed_steps"] for r in data.values()),
            retries=sum(r["retries"] for r in data.values()),
            per_correct={
                u: (v + setup[mode].get(u, 0)) / correct if correct else None
                for u, v in total.items()
            },
        )
    return dict(
        meta=meta,
        quality=quality,
        rows=rows,
        groups=groups,
        diagnostics=diagnostics,
        performance=perf,
        totals=totals,
        clients=clients,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(mode=0o700)
    os.environ.update(
        HOME=str(work), TMPDIR=str(work), HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1"
    )
    os.environ.pop("PYTHONPATH", None)
    for name in list(os.environ):
        if name.startswith(("MEMPALACE_", "MEMPAL_")):
            del os.environ[name]
    sets = verify(development=args.development)
    meta, counter, skill = provenance(work, args.revision, args.wheel)
    if args.development:
        meta["development"] = True
    meta["mine_ms"], meta["inventory"] = prepare(work, sets)
    report = evaluate(work, sets, meta, counter, skill)
    (work / "results.json").write_bytes(encode(report))
    print(report["performance"])


if __name__ == "__main__":
    main()
