"""Measure synthetic mining with the selected interpreter and offline MiniLM.

From the benchmark directory, with HF_HOME set after an explicit fetch-model:
    python profile_workloads.py NEW_DIRECTORY project > measures.jsonl
Use a disposable HOME and an interpreter with the target package installed.
Each JSON line after the package path records one attempt. Keep raw results
private as they include local paths. Run both targets in alternating order.
Durations in ms are inclusive and can overlap. Inputs and palaces are disposable.
"""

import argparse
import hashlib
import json
import os
import random
import sys
from collections import Counter
from contextlib import ExitStack, redirect_stdout
from functools import wraps
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

SIZES = {"small": (1, 6), "project": (1, 96), "large": (4, 220)}
TARGET = "tariffs.py"


def fixture(root, size):
    """Build stable source bytes, duplicate names across wings and a long size tail."""
    wings, files = SIZES[size]
    root.mkdir()
    digest = hashlib.sha256()
    sizes = []
    for i in range(wings):
        folder = root / f"atlas{i}"
        folder.mkdir()
        rng = random.Random(17 + i)
        sources = {
            "mempalace.yaml": f"wing: atlas{i}\nrooms:\n  - name: general\n    description: All sources\n",
            TARGET: f'def glacier_surcharge(distance):\n    """Calculate the winter freight premium for frozen routes in zone {i}."""\n    return distance * {17 + i}\n',
            "guide.md": f"# Freight policy\n\nWinter shipments crossing frozen lakes incur a premium per kilometre in zone {i}.\n",
        }
        for n in range(files):
            domain = rng.choice(
                ["billing", "routes", "warehouse", "calendar", "inventory", "orders"]
            )
            count = min(42, max(1, int(rng.lognormvariate(1.1, 1.15))))
            lines = [f"def reconcile(items):\n    total = {n + i}\n"]
            for k in range(count):
                lines.append(f"    total += items.get('{domain}_{k}', 0) * {k + 2}\n")
            sources[f"{domain}/unit_{n}.py"] = "".join(lines) + "    return total\n"
        for name, content in sorted(sources.items()):
            path = folder / name
            path.parent.mkdir(exist_ok=True)
            data = content.encode()
            path.write_bytes(data)
            sizes.append(len(data))
            digest.update(path.relative_to(root).as_posix().encode() + b"\0" + data + b"\0")
    return dict(sha256=digest.hexdigest(), sizes=sizes, wings=wings)


class Probe(ExitStack):
    """Count completed operations. Inject one interrupt before an embedding batch commits."""

    def __init__(self):
        super().__init__()
        self.count = Counter()
        self.ns = Counter()
        self.interrupt: str | None = None

    def observe(self, owner, name, label, units=None):
        original = getattr(owner, name)

        @wraps(original)
        def measured(*args, **kwargs):
            start = perf_counter_ns()
            try:
                result = original(*args, **kwargs)
            finally:
                self.ns[label] += perf_counter_ns() - start
            self.count[label] += 1
            if units:
                self.count[units] += len(result)
            if label == "prepare" and self.interrupt == "prepare" and self.count["prepare"] == 4:
                self.interrupt = None
                self.count["discarded_chunks"] += len(result)
                raise KeyboardInterrupt
            if label == "embed":
                if (args[1] if len(args) > 1 else kwargs["texts"]) == ["warmup"]:
                    self.count["warmup_vectors"] += 1
                elif self.interrupt == "embed":
                    self.interrupt = None
                    self.count["discarded_vectors"] += len(result)
                    raise KeyboardInterrupt
            return result

        self.enter_context(patch.object(owner, name, measured))

    def storage(self, module):
        self.observe(module._FastEmbedder, "__init__", "model")
        self.observe(module._FastEmbedder, "compute_source_embeddings", "embed", "vectors")
        store = module.LanceStore
        for name in (
            "__init__",
            "count_by_pair",
            "scan_wing_metadata",
            "_scan_columns",
            "query",
            "replace_mined_sources",
            "upsert",
        ):
            self.observe(store, name, "db" if name == "__init__" else name)

    def mining(self):
        from mempalace_code import storage
        from mempalace_code.mining import orchestrator as miner

        self.storage(storage)
        self.observe(storage, "is_canonical_project_source", "canonical")
        self.observe(storage, "_canonical_project_root", "root")
        self.observe(miner, "scan_project", "walk", "discovered")
        self.observe(miner, "_collect_specs_for_file", "prepare", "chunks")
        self.observe(miner, "add_drawers_batch", "batch")
        for name in (
            "_file_hash",
            "_bulk_existing_file_hashes",
            "_source_file_layout",
            "load_config",
        ):
            self.observe(miner, name, name)
        if hasattr(miner, "protect_drawers"):
            from mempalace_code import credentials

            self.observe(credentials, "_spans", "spans")

    def reset(self):
        self.count.clear()
        self.ns.clear()

    def data(self):
        return dict(counts=dict(self.count), ms={k: v / 1e6 for k, v in self.ns.items()})


def exercise_partial(folder, step):
    """Interrupt the fourth changed file, then measure how much work repeats."""
    for n in range(12):
        (folder / f"tiny{n + 2}.py").write_text(f"def verified_{n}():\n    return {n + 401}\n")
    step("partial", partial=True)
    step("retry")


def process_peak_kib():
    """Process lifetime high-water mark, including all prior steps."""
    if sys.platform not in {"darwin", "linux"}:
        return None
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak // 1024 if sys.platform == "darwin" else peak


def run(output, size):
    """Mine every wing, then exercise incremental work and recovery on the first."""
    from mempalace_code import storage
    from mempalace_code.mining.orchestrator import mine

    output.mkdir()
    print(
        json.dumps(
            {
                "step": "origin",
                "package": storage.__file__,
                "load": os.getloadavg() if hasattr(os, "getloadavg") else None,
            }
        ),
        flush=True,
    )
    root = output / "source"
    manifest = fixture(root, size)
    palace = output / "palace"
    folder = root / "atlas0"
    stream = sys.stdout
    with (output / "mine.log").open("w") as log, redirect_stdout(log), Probe() as probe:
        probe.mining()

        def step(name, project=folder, *, partial=False):
            probe.reset()
            if partial:
                probe.interrupt = "prepare"
            elif name == "interrupt":
                probe.interrupt = "embed"
            start = perf_counter_ns()
            cpu = process_time_ns()
            try:
                result = mine(str(project), str(palace), wing_override=project.name)
            except KeyboardInterrupt:
                if not probe.count["discarded_vectors"] and not probe.count["discarded_chunks"]:
                    raise
                result = {"interrupted": True}
            elapsed = (perf_counter_ns() - start) / 1e6
            used = (process_time_ns() - cpu) / 1e6
            row = dict(
                step=name,
                wall=elapsed,
                cpu=used,
                load=os.getloadavg() if hasattr(os, "getloadavg") else None,
                peak_kib=process_peak_kib(),
                **probe.data(),
                result=result,
            )
            if name == "full":
                row.update(manifest)
            row["bytes"] = sum(p.stat().st_size for p in palace.rglob("*") if p.is_file())
            row["rows"] = storage.open_store(str(palace), create=False, read_only=True).count()
            print(json.dumps(row), file=stream, flush=True)
            if result.get("files_failed") or probe.interrupt:
                raise RuntimeError(name)

        for i in range(SIZES[size][0]):
            step("full" if not i else f"wing{i}", root / f"atlas{i}")
        step("unchanged")
        if size == "small":
            return
        item = next(folder.glob("*/unit_0.py"))
        item.write_text(item.read_text().replace("return total", "return total + 37"))
        step("one")
        if size == "large":
            step("settled")
            return
        for n in range(80):
            (folder / f"tiny{n}.py").write_text(f"def item_{n}():\n    return {n}\n")
        step("tiny")
        for n in range(2):
            (folder / f"ledger{n}.py").write_text(
                "".join(
                    f"def ledger_{k}(subtotal):\n    return subtotal * {k + n}  # regional allocation, including customs charges and domestic shipment costs\n\n"
                    for k in range(130)
                )
            )
        step("large_files")
        renamed = item.with_name("renamed.py")
        item.rename(renamed)
        step("rename")
        moved = folder / renamed.name
        renamed.rename(moved)
        step("move")
        moved.unlink()
        step("delete")
        (folder / ".gitignore").write_text("tiny1.py\n")
        step("exclude")
        for n in range(12):
            (folder / f"tiny{n + 2}.py").write_text(f"def adjusted_{n}():\n    return {n + 72}\n")
        step("interrupt")
        step("resume")
        exercise_partial(folder, step)
        step("settled")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("size", choices=SIZES)
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    run(args.output.absolute(), args.size)
