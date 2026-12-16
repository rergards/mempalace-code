"""Shared source selection for benchmarks that mine repository trees."""

from pathlib import Path

from mempalace_code import miner

EVALUATION_DIR = Path("benchmarks/source_eval")


def scan_corpus(project_dir: str | Path) -> list[Path]:
    """Prune the evaluation before walking a checkout, including a copied checkout."""
    root = Path(project_dir).resolve()
    excluded = root / EVALUATION_DIR
    if not excluded.is_dir():
        return miner.scan_project(str(root))
    return miner.scan_project(str(root), hard_exclude_dirs=[excluded])
