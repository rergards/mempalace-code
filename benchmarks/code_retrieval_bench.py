#!/usr/bin/env python3
"""
Code retrieval benchmark for mempalace chunking strategies.

Mines a local repo, runs known-answer developer questions, and compares
file-level retrieval quality for naive, smart, and tree-sitter chunking.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import gc
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

if TYPE_CHECKING:
    from collections.abc import Iterable

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_COMPATIBILITY_MODE_REQUESTED = "--check-minilm-runtime-compatibility" in sys.argv[1:]
if not _COMPATIBILITY_MODE_REQUESTED:
    sys.path.insert(0, str(_PROJECT_ROOT))

    import mempalace_code.miner as miner  # noqa: E402
    import mempalace_code.mining.chunkers as mining_chunkers  # noqa: E402
    import mempalace_code.searcher as searcher  # noqa: E402
    from benchmarks.corpus import scan_corpus  # noqa: E402
    from mempalace_code.storage import DEFAULT_EMBED_MODEL, open_store  # noqa: E402
    from mempalace_code.version import __version__  # noqa: E402

SUPPORTED_MODES = ("naive", "smart", "treesitter")
SEARCH_PATHS = ("store.query", "code_search", "code_search_hybrid")
PATH_CANDIDATE_LIMITS = {
    "store.query": 10,
    "code_search": 30,
    "code_search_hybrid": 50,
}
REPORT_SCHEMA_VERSION = 2
DEFAULT_DATASET = Path(__file__).resolve().parent / "data" / "code_retrieval_queries.json"
NAIVE_WINDOW_LINES = 80
NAIVE_OVERLAP_LINES = 10
RETRIEVAL_QUALITY_FACTS = Path(__file__).resolve().parent / "retrieval_quality_facts.json"
MINILM_COMPATIBILITY_FIXTURE = (
    Path(__file__).resolve().parent / "minilm_runtime_compatibility_fixture.json"
)
MINILM_FIXTURE_SHA256 = "0a71e40e8685563c48d9e4db51ee787ae9ab30dbaf4714bb58a92004b83970b8"
MINILM_FIXTURE_RECOVERY = "git restore benchmarks/minilm_runtime_compatibility_fixture.json"
MINILM_CACHE_RECOVERY = "mempalace-code fetch-model --model all-MiniLM-L6-v2 --force"
MINILM_INSTALL_RECOVERY = "python -m pip install dist/*.whl"
MINILM_RUNTIME_BLOCKER = "persistent failure is a runtime/dependency compatibility blocker"
MINILM_ANNOTATION_TITLE = "MiniLM runtime compatibility"


class BenchError(Exception):
    """Expected user-facing benchmark failure."""


def _github_compatibility_annotation(exc: BenchError) -> str:
    data = f"ERROR: {exc}"
    data = data.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return f"::error title={MINILM_ANNOTATION_TITLE}::{data}"


def _fixture_error(predicate: str = "fixture_schema") -> BenchError:
    return BenchError(
        f"MiniLM compatibility {predicate} failed; recovery: {MINILM_FIXTURE_RECOVERY}"
    )


def _require_exact_keys(value: object, expected: set[str]) -> dict:
    if not isinstance(value, dict) or set(value) != expected:
        raise _fixture_error()
    return value


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    value = {}
    for key, item in pairs:
        if key in value:
            raise _fixture_error()
        value[key] = item
    return value


def _finite_number(value: object) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _load_minilm_compatibility_fixture(path: Path = MINILM_COMPATIBILITY_FIXTURE) -> dict:
    """Load and strictly validate the immutable former-runtime fixture."""
    try:
        raw = path.read_bytes()
        fixture = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)
        fixture = _require_exact_keys(
            fixture,
            {
                "compatibility",
                "dimensions",
                "former_runtime",
                "former_vectors",
                "generation_command",
                "model",
                "normalized",
                "schema_version",
                "texts",
            },
        )
        model = _require_exact_keys(
            fixture["model"], {"alias", "identifier", "max_sequence_length", "revision"}
        )
        if model != {
            "alias": "all-MiniLM-L6-v2",
            "identifier": "sentence-transformers/all-MiniLM-L6-v2",
            "max_sequence_length": 256,
            "revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        }:
            raise _fixture_error()
        if (
            fixture["schema_version"] != 1
            or isinstance(fixture["schema_version"], bool)
            or fixture["dimensions"] != 384
            or isinstance(fixture["dimensions"], bool)
            or fixture["normalized"] is not True
            or not isinstance(fixture["generation_command"], str)
            or not fixture["generation_command"].strip()
        ):
            raise _fixture_error()
        texts = fixture["texts"]
        if (
            not isinstance(texts, list)
            or len(texts) != 5
            or any(not isinstance(text, str) or not text.strip() for text in texts)
        ):
            raise _fixture_error()
        former_runtime = _require_exact_keys(
            fixture["former_runtime"], {"device", "python", "sentence_transformers", "torch"}
        )
        if former_runtime["device"] != "cpu" or any(
            not isinstance(value, str) or not value for value in former_runtime.values()
        ):
            raise _fixture_error()

        vectors = fixture["former_vectors"]
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise _fixture_error()
        for vector in vectors:
            if (
                not isinstance(vector, list)
                or len(vector) != fixture["dimensions"]
                or any(not _finite_number(value) for value in vector)
                or not math.isclose(
                    math.sqrt(sum(value * value for value in vector)),
                    1.0,
                    rel_tol=0.0,
                    abs_tol=1e-6,
                )
            ):
                raise _fixture_error()

        compatibility = _require_exact_keys(
            fixture["compatibility"],
            {"maximum_similarity_matrix_delta", "minimum_paired_cosine", "neighbor_order"},
        )
        minimum_cosine = compatibility["minimum_paired_cosine"]
        maximum_delta = compatibility["maximum_similarity_matrix_delta"]
        if (
            not _finite_number(minimum_cosine)
            or not 0.0 <= minimum_cosine <= 1.0
            or not _finite_number(maximum_delta)
            or maximum_delta < 0.0
        ):
            raise _fixture_error()
        expected_neighbors = set(range(len(texts)))
        orders = compatibility["neighbor_order"]
        if not isinstance(orders, list) or len(orders) != len(texts):
            raise _fixture_error()
        for index, order in enumerate(orders):
            if (
                not isinstance(order, list)
                or any(isinstance(item, bool) or not isinstance(item, int) for item in order)
                or set(order) != expected_neighbors - {index}
                or len(order) != len(texts) - 1
            ):
                raise _fixture_error()
        if hashlib.sha256(raw).hexdigest() != MINILM_FIXTURE_SHA256:
            raise _fixture_error("fixture_hash")
    except (KeyError, TypeError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise _fixture_error() from exc
    return fixture


def _active_distribution_package_root() -> Path:
    """Resolve mempalace_code from active distribution metadata, including editable installs."""
    try:
        distribution = importlib.metadata.distribution("mempalace-code")
    except importlib.metadata.PackageNotFoundError as exc:
        raise BenchError(
            f"active mempalace-code distribution is not installed; recovery: {MINILM_INSTALL_RECOVERY}"
        ) from exc

    direct_url_text = distribution.read_text("direct_url.json")
    if direct_url_text:
        try:
            direct_url = json.loads(direct_url_text)
            parsed = urlparse(direct_url["url"])
            editable = direct_url.get("dir_info", {}).get("editable") is True
        except (KeyError, TypeError, json.JSONDecodeError) as exc:
            raise BenchError(
                "active mempalace-code distribution metadata is malformed; "
                f"recovery: {MINILM_INSTALL_RECOVERY}"
            ) from exc
        if editable and parsed.scheme == "file":
            file_path = url2pathname(unquote(parsed.path))
            if parsed.netloc:
                file_path = f"//{parsed.netloc}{file_path}"
            package_root = Path(file_path) / "mempalace_code"
        else:
            package_root = Path(str(distribution.locate_file("mempalace_code")))
    else:
        package_root = Path(str(distribution.locate_file("mempalace_code")))

    try:
        package_root = package_root.resolve(strict=True)
    except OSError as exc:
        raise BenchError(
            f"active mempalace-code package root is unavailable; recovery: {MINILM_INSTALL_RECOVERY}"
        ) from exc
    if not package_root.is_dir():
        raise BenchError(
            f"active mempalace-code package root is unavailable; recovery: {MINILM_INSTALL_RECOVERY}"
        )
    return package_root


def _import_installed_storage():
    """Import storage from the active distribution, never from checkout shadowing."""
    runtime_root = _active_distribution_package_root()
    sys.path.insert(0, str(runtime_root.parent))
    try:
        storage = importlib.import_module("mempalace_code.storage")
    except Exception as exc:
        raise BenchError(
            f"installed MiniLM runtime is unavailable; recovery: {MINILM_INSTALL_RECOVERY}"
        ) from exc
    try:
        storage_file = Path(storage.__file__).resolve(strict=True)
    except (OSError, TypeError) as exc:
        raise BenchError(
            f"installed MiniLM runtime is unavailable; recovery: {MINILM_INSTALL_RECOVERY}"
        ) from exc
    if not storage_file.is_relative_to(runtime_root):
        raise BenchError(
            f"installed MiniLM runtime is shadowed; recovery: {MINILM_INSTALL_RECOVERY}"
        )
    return storage


def _cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    return dot / (left_norm * right_norm)


def _validate_current_vectors(fixture: dict, current: object) -> dict:
    dimensions = fixture["dimensions"]
    if not isinstance(current, list) or len(current) != len(fixture["texts"]):
        observed_count = len(current) if isinstance(current, list) else "not-a-list"
        raise BenchError(
            "MiniLM compatibility current_vector_shape failed: "
            f"observed_vector_count={observed_count} "
            f"expected_vector_count={len(fixture['texts'])}; "
            f"cache refresh-and-retry: {MINILM_CACHE_RECOVERY}; {MINILM_RUNTIME_BLOCKER}"
        )
    for index, vector in enumerate(current):
        if not isinstance(vector, list) or len(vector) != dimensions:
            observed_dimensions = len(vector) if isinstance(vector, list) else "not-a-list"
            raise BenchError(
                "MiniLM compatibility current_vector_shape failed: "
                f"vector_index={index} observed_dimensions={observed_dimensions} "
                f"expected_dimensions={dimensions}; "
                f"cache refresh-and-retry: {MINILM_CACHE_RECOVERY}; {MINILM_RUNTIME_BLOCKER}"
            )
        if any(not _finite_number(value) for value in vector):
            observed_norm = "non-finite"
        else:
            observed_norm = f"{math.sqrt(sum(value * value for value in vector)):.17g}"
        if observed_norm == "non-finite" or not math.isclose(
            float(observed_norm), 1.0, rel_tol=0.0, abs_tol=1e-6
        ):
            raise BenchError(
                "MiniLM compatibility current_vector_norm failed: "
                f"vector_index={index} observed_norm={observed_norm} "
                "expected_norm=1 absolute_tolerance=1e-06; "
                f"cache refresh-and-retry: {MINILM_CACHE_RECOVERY}; {MINILM_RUNTIME_BLOCKER}"
            )

    former = fixture["former_vectors"]
    paired = [_cosine(left, right) for left, right in zip(former, current, strict=True)]
    maximum_delta = max(
        abs(_cosine(former[i], former[j]) - _cosine(current[i], current[j]))
        for i in range(len(current))
        for j in range(len(current))
    )
    order = [
        [
            j
            for j in sorted(
                range(len(current)), key=lambda j: (-_cosine(current[i], current[j]), j)
            )
            if j != i
        ]
        for i in range(len(current))
    ]
    compatibility = fixture["compatibility"]
    minimum_paired = min(paired)
    if minimum_paired < compatibility["minimum_paired_cosine"]:
        raise BenchError(
            "MiniLM compatibility minimum_paired_cosine failed: "
            f"observed={minimum_paired:.17g} "
            f"expected_minimum={compatibility['minimum_paired_cosine']:.17g}; "
            f"cache refresh-and-retry: {MINILM_CACHE_RECOVERY}; {MINILM_RUNTIME_BLOCKER}"
        )
    if maximum_delta > compatibility["maximum_similarity_matrix_delta"]:
        raise BenchError(
            "MiniLM compatibility maximum_similarity_matrix_delta failed: "
            f"observed={maximum_delta:.17g} "
            f"expected_maximum={compatibility['maximum_similarity_matrix_delta']:.17g}; "
            f"cache refresh-and-retry: {MINILM_CACHE_RECOVERY}; {MINILM_RUNTIME_BLOCKER}"
        )
    for index, (observed_order, expected_order) in enumerate(
        zip(order, compatibility["neighbor_order"], strict=True)
    ):
        if observed_order != expected_order:
            raise BenchError(
                "MiniLM compatibility neighbor_order failed: "
                f"row_index={index} observed={observed_order} expected={expected_order}; "
                f"cache refresh-and-retry: {MINILM_CACHE_RECOVERY}; {MINILM_RUNTIME_BLOCKER}"
            )
    return {
        "fixture": MINILM_COMPATIBILITY_FIXTURE.name,
        "model": fixture["model"]["alias"],
        "texts": len(current),
        "dimensions": dimensions,
    }


def run_minilm_runtime_compatibility(_repo_dir: Path) -> dict:
    """Compare the installed offline FastEmbed runtime with the public fixture."""
    fixture = _load_minilm_compatibility_fixture()
    storage = _import_installed_storage()
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    try:
        current = storage._FastEmbedder(local_files_only=True).compute_source_embeddings(
            fixture["texts"]
        )
    except Exception as exc:
        raise BenchError(
            f"MiniLM runtime cache is unavailable; recovery: {MINILM_CACHE_RECOVERY}"
        ) from exc
    return _validate_current_vectors(fixture, current)


def load_dataset(path: Path, limit: int | None = None) -> list[dict]:
    """Load and validate query records."""
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise BenchError("dataset must be a JSON list")
    if limit is not None:
        if limit <= 0:
            raise BenchError("--limit must be positive")
        records = records[:limit]
    if not records:
        raise BenchError("dataset must contain at least one record")

    required = {"id", "query", "expected_files", "category", "match_kind"}
    seen_ids = set()
    for idx, record in enumerate(records):
        if not isinstance(record, dict):
            raise BenchError(f"dataset record {idx} must be an object")
        missing = sorted(required - set(record))
        if missing:
            raise BenchError(f"dataset record {idx} is missing: {', '.join(missing)}")
        if not isinstance(record["id"], str) or not record["id"]:
            raise BenchError(f"dataset record {idx} id must be a non-empty string")
        if record["id"] in seen_ids:
            raise BenchError(f"dataset record {record['id']} has a duplicate id")
        seen_ids.add(record["id"])
        if not isinstance(record["query"], str) or not record["query"]:
            raise BenchError(f"dataset record {record['id']} query must be a non-empty string")
        if not isinstance(record["category"], str) or not record["category"]:
            raise BenchError(f"dataset record {record['id']} category must be a non-empty string")
        expected_files = record["expected_files"]
        if (
            not isinstance(expected_files, list)
            or not expected_files
            or any(not isinstance(expected, str) or not expected for expected in expected_files)
        ):
            raise BenchError(
                f"dataset record {record['id']} expected_files must be a non-empty list of strings"
            )
        if len(set(expected_files)) != len(expected_files):
            raise BenchError(f"dataset record {record['id']} expected_files must be unique")
        match_kind = record["match_kind"]
        if match_kind not in {"symbol", "file_only"}:
            raise BenchError(
                f"dataset record {record['id']} match_kind must be 'symbol' or 'file_only'"
            )
        expected_symbols = record.get("expected_symbols")
        if match_kind == "symbol":
            if (
                not isinstance(expected_symbols, list)
                or not expected_symbols
                or any(not isinstance(symbol, str) or not symbol for symbol in expected_symbols)
            ):
                raise BenchError(
                    f"dataset record {record['id']} expected_symbols must be a non-empty list "
                    "of strings for symbol matches"
                )
            if len(set(expected_symbols)) != len(expected_symbols):
                raise BenchError(f"dataset record {record['id']} expected_symbols must be unique")
        elif "expected_symbols" in record:
            raise BenchError(
                f"dataset record {record['id']} file_only matches must omit expected_symbols"
            )
    return records


def normalize_modes(raw: str) -> list[str]:
    """Parse a comma-separated mode list and reject unsupported modes before mining."""
    modes = [part.strip() for part in raw.split(",") if part.strip()]
    invalid = [mode for mode in modes if mode not in SUPPORTED_MODES]
    if not modes or invalid:
        supported = ", ".join(SUPPORTED_MODES)
        bad = ", ".join(invalid or ["<empty>"])
        raise BenchError(f"unsupported mode(s): {bad}; supported modes: {supported}")
    return modes


def _source_identity(source_file: str) -> tuple[str, str]:
    source = source_file.replace("\\", "/")
    return source, Path(source).name


def file_matches_expected(source_file: str, expected_file: str) -> bool:
    """Match a basename or complete normalized path suffix on segment boundaries."""
    source, basename = _source_identity(source_file)
    expected = expected_file.replace("\\", "/").strip("/")
    if "/" not in expected:
        return basename == expected
    return source == expected or source.endswith(f"/{expected}")


def hit_at_k(
    metadatas: list[dict],
    expected_files: list[str],
    k: int,
    expected_symbols: list[str] | None = None,
) -> bool:
    """Return True when any expected file appears within top-k result metadata."""
    return rank_of_first_hit(metadatas[:k], expected_files, expected_symbols) is not None


def rank_of_first_hit(
    metadatas: list[dict],
    expected_files: list[str],
    expected_symbols: list[str] | None = None,
) -> int | None:
    """Return the first same-hit file and optional exact-symbol match."""
    for rank, meta in enumerate(metadatas, start=1):
        source_file = meta.get("source_file", "")
        file_match = any(
            file_matches_expected(source_file, expected) for expected in expected_files
        )
        symbol_match = expected_symbols is None or meta.get("symbol_name") in expected_symbols
        if file_match and symbol_match:
            return rank
    return None


def scan_corpus_files(repo_dir: Path) -> list[Path]:
    """Scan readable source files using the same project scanner as mining."""
    return sorted(scan_corpus(repo_dir), key=lambda p: str(p))


def validate_dataset(repo_dir: Path, records: list[dict]) -> int:
    """Validate expected paths and Python declarations against the current corpus."""
    scanned = [str(path.relative_to(repo_dir)) for path in scan_corpus_files(repo_dir)]
    failures = []
    for record in records:
        resolved_files = []
        for expected in record["expected_files"]:
            matches = [source for source in scanned if file_matches_expected(source, expected)]
            if not matches:
                failures.append((record["id"], expected))
                print(f"FAIL {record['id']}: missing {expected}")
            else:
                resolved_files.extend(matches)
                print(f"PASS {record['id']}: {expected}")
        if record["match_kind"] == "symbol" and resolved_files:
            declared = set()
            for source in resolved_files:
                path = repo_dir / source
                if path.suffix != ".py":
                    continue
                try:
                    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
                except (OSError, SyntaxError) as exc:
                    failures.append((record["id"], f"unreadable declaration owner: {source}"))
                    print(f"FAIL {record['id']}: cannot parse declarations in {source}: {exc}")
                    continue
                declared.update(
                    node.name
                    for node in ast.walk(tree)
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                )
            missing_symbols = [
                symbol for symbol in record["expected_symbols"] if symbol not in declared
            ]
            if len(missing_symbols) == len(record["expected_symbols"]):
                failures.append((record["id"], "expected declaration"))
                print(
                    f"FAIL {record['id']}: no expected declaration in owner files: "
                    f"{', '.join(record['expected_symbols'])}"
                )
            else:
                print(
                    f"PASS {record['id']}: declaration "
                    f"{', '.join(symbol for symbol in record['expected_symbols'] if symbol in declared)}"
                )
    if failures:
        return 1
    print(f"PASS dataset: {len(records)} queries")
    return 0


@contextlib.contextmanager
def smart_chunking_only(enabled: bool):
    """Temporarily suppress tree-sitter parser lookup for benchmark smart mode."""
    if not enabled:
        yield
        return
    original = mining_chunkers.get_parser
    mining_chunkers.get_parser = lambda _language: None
    try:
        yield
    finally:
        mining_chunkers.get_parser = original


def _repo_commit(repo_dir: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "--short", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _index_size_mb(palace_path: Path) -> float:
    lance_dir = palace_path / "lance"
    if not lance_dir.exists():
        return 0.0
    size = sum(path.stat().st_size for path in lance_dir.rglob("*") if path.is_file())
    return size / (1024 * 1024)


def _source_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _naive_windows(lines: list[str]) -> Iterable[tuple[int, str]]:
    step = max(1, NAIVE_WINDOW_LINES - NAIVE_OVERLAP_LINES)
    for chunk_index, start in enumerate(range(0, len(lines), step)):
        window = lines[start : start + NAIVE_WINDOW_LINES]
        text = "\n".join(window).strip()
        if text:
            yield chunk_index, text


def mine_naive(repo_dir: Path, palace_path: Path):
    """Mine readable files using benchmark-only fixed line windows."""
    store = open_store(str(palace_path), create=True, embed_model=DEFAULT_EMBED_MODEL)
    files = scan_corpus_files(repo_dir)
    ids = []
    documents = []
    metadatas = []

    for filepath in files:
        try:
            content = filepath.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            continue
        if len(content) < miner.MIN_CHUNK:
            continue
        language = miner.detect_language(filepath, content)
        rel_source = str(filepath.resolve())
        source_hash = _source_hash(content)
        for chunk_index, text in _naive_windows(content.splitlines()):
            symbol_name, symbol_type = miner.extract_symbol(text, language)
            drawer_id = hashlib.md5(
                f"naive:{rel_source}:{chunk_index}".encode(),
                usedforsecurity=False,
            ).hexdigest()
            ids.append(f"drawer_code_bench_general_{drawer_id[:16]}")
            documents.append(text)
            metadatas.append(
                {
                    "wing": "code-bench",
                    "room": "general",
                    "source_file": rel_source,
                    "chunk_index": chunk_index,
                    "added_by": "bench",
                    "filed_at": datetime.now(UTC).isoformat(),
                    "language": language,
                    "symbol_name": symbol_name,
                    "symbol_type": symbol_type,
                    "source_hash": source_hash,
                    "extractor_version": __version__,
                    "chunker_strategy": "naive_fixed_window_v1",
                }
            )

    if ids:
        store.upsert(ids=ids, documents=documents, metadatas=metadatas)
    return store, len(ids), {"tree_sitter_available": False, "mode_degraded": False}


def mine_with_miner(repo_dir: Path, palace_path: Path, mode: str):
    """Mine through production process_file, with benchmark-local mode isolation."""
    store = open_store(str(palace_path), create=True, embed_model=DEFAULT_EMBED_MODEL)
    files = scan_corpus_files(repo_dir)
    project_path = repo_dir.resolve()
    rooms = [{"name": "general", "description": "Code retrieval benchmark corpus"}]

    with smart_chunking_only(mode == "smart"):
        total = 0
        for filepath in files:
            total += miner.process_file(
                filepath=filepath,
                project_path=project_path,
                collection=store,
                wing="code-bench",
                rooms=rooms,
                agent="bench",
                dry_run=False,
            )

    strategies = _chunker_strategies(store)
    tree_sitter_available = mining_chunkers.STRATEGY_TREESITTER in strategies
    return (
        store,
        total,
        {
            "tree_sitter_available": tree_sitter_available if mode == "treesitter" else False,
            "mode_degraded": mode == "treesitter" and not tree_sitter_available,
            "chunker_strategies": sorted(strategies),
        },
    )


def _chunker_strategies(store) -> set[str]:
    rows = store.get(include=["metadatas"], limit=100000)
    return {
        meta.get("chunker_strategy", "")
        for meta in rows.get("metadatas", [])
        if meta.get("chunker_strategy")
    }


def mine_mode(repo_dir: Path, palace_path: Path, mode: str):
    if mode == "naive":
        return mine_naive(repo_dir, palace_path)
    return mine_with_miner(repo_dir, palace_path, mode)


def _query_path(store, palace_path: Path, record: dict, path: str) -> list[dict]:
    if path == "store.query":
        results = store.query(
            query_texts=[record["query"]],
            n_results=10,
            include=["documents", "metadatas", "distances"],
        )
        return results.get("metadatas", [[]])[0] if results.get("metadatas") else []

    rerank = "hybrid" if path == "code_search_hybrid" else None
    results = searcher.code_search(str(palace_path), record["query"], n_results=10, rerank=rerank)
    if "error" in results:
        raise BenchError(f"{path} failed for {record['id']}: {results['error']}")
    return results.get("results", [])


@contextlib.contextmanager
def supported_search_store(store):
    """Route supported code_search calls to the lifecycle-owned benchmark store."""
    original = searcher.open_store

    def use_existing_store(*_args, **_kwargs):
        return store

    searcher.open_store = use_existing_store
    try:
        yield
    finally:
        searcher.open_store = original


def run_queries(
    store, palace_path: Path, records: list[dict], path: str
) -> tuple[list[dict], list[float]]:
    """Evaluate one supported retrieval path without hiding errors or misses."""
    per_query = []
    latencies = []
    for record in records:
        t0 = time.time()
        metas = _query_path(store, palace_path, record, path)
        latencies.append((time.time() - t0) * 1000)
        symbols = record["expected_symbols"] if record["match_kind"] == "symbol" else None
        rank = rank_of_first_hit(metas, record["expected_files"], symbols)
        per_query.append(
            {
                "id": record["id"],
                "query": record["query"],
                "category": record["category"],
                "expected_files": record["expected_files"],
                "match_kind": record["match_kind"],
                "expected_symbols": record.get("expected_symbols"),
                "path": path,
                "rank": rank,
                "hit_at_5": rank is not None and rank <= 5,
                "hit_at_10": rank is not None and rank <= 10,
                "top5_files": [meta.get("source_file", "") for meta in metas[:5]],
                "top5_symbols": [meta.get("symbol_name", "") for meta in metas[:5]],
            }
        )
    return per_query, latencies


def aggregate_results(per_query: list[dict], latencies: list[float]) -> dict:
    def summarize(rows: list[dict]) -> dict:
        count = len(rows)
        if not count:
            return {"query_count": 0, "R@5": None, "R@10": None, "MRR": None}
        return {
            "query_count": count,
            "R@5": sum(1 for row in rows if row["hit_at_5"]) / count,
            "R@10": sum(1 for row in rows if row["hit_at_10"]) / count,
            "MRR": sum(1 / row["rank"] for row in rows if row["rank"]) / count,
        }

    by_category = defaultdict(list)
    for row in per_query:
        by_category[row["category"]].append(row)
    return {
        "query_latency_avg_ms": sum(latencies) / len(latencies) if latencies else 0.0,
        "populations": {
            kind: summarize([row for row in per_query if row["match_kind"] == kind])
            for kind in ("symbol", "file_only")
        },
        "per_category": {
            category: summarize(rows) for category, rows in sorted(by_category.items())
        },
    }


def run_mode(repo_dir: Path, mode: str, records: list[dict]) -> dict:
    tmp_dir = Path(tempfile.mkdtemp(prefix=f"code_bench_{mode}_"))
    store = None
    try:
        t0 = time.time()
        store, chunk_count, mode_meta = mine_mode(repo_dir, tmp_dir, mode)
        embed_time_s = time.time() - t0
        paths = {}
        with supported_search_store(store):
            for path in SEARCH_PATHS:
                per_query, latencies = run_queries(store, tmp_dir, records, path)
                metrics = aggregate_results(per_query, latencies)
                paths[path] = {
                    "ordering": "storage-ranked" if path != "code_search_hybrid" else "hybrid",
                    "requested_results": 10,
                    "candidate_fetch_limit": PATH_CANDIDATE_LIMITS[path],
                    **metrics,
                    "per_query": per_query,
                }
        return {
            "chunk_count": chunk_count,
            "embed_time_s": embed_time_s,
            "index_size_mb": _index_size_mb(tmp_dir),
            "paths": paths,
            **mode_meta,
        }
    finally:
        store = None
        gc.collect()
        shutil.rmtree(tmp_dir, ignore_errors=True)


def build_comparison(modes: dict) -> dict:
    """Build compact table-friendly comparison metrics."""
    return {
        mode: {
            path: {
                "symbol": result["paths"][path]["populations"]["symbol"],
                "file_only": result["paths"][path]["populations"]["file_only"],
                "query_latency_avg_ms": result["paths"][path]["query_latency_avg_ms"],
            }
            for path in SEARCH_PATHS
        }
        for mode, result in modes.items()
    }


def print_table(modes: dict) -> None:
    print(f"\nCode retrieval results (schema={REPORT_SCHEMA_VERSION}, model={DEFAULT_EMBED_MODEL})")
    print("mode          path                population  count  R@5    R@10   MRR")
    print("------------  ------------------  ----------  -----  -----  -----  -----")
    for mode, result in modes.items():
        for path, path_result in result["paths"].items():
            for population, metrics in path_result["populations"].items():
                values = [metrics[name] for name in ("R@5", "R@10", "MRR")]
                formatted = ["null" if value is None else f"{value:.3f}" for value in values]
                print(
                    f"{mode:<12}  {path:<18}  {population:<10}  "
                    f"{metrics['query_count']:>5}  {formatted[0]:>5}  "
                    f"{formatted[1]:>5}  {formatted[2]:>5}"
                )


def run_benchmark(repo_dir: Path, dataset_path: Path, modes: list[str], limit: int | None) -> dict:
    records = load_dataset(dataset_path, limit)
    mode_results = {mode: run_mode(repo_dir, mode, records) for mode in modes}
    return {
        "meta": {
            "report_schema_version": REPORT_SCHEMA_VERSION,
            "date": datetime.now(UTC).isoformat(),
            "repo_path": str(repo_dir),
            "repo_name": repo_dir.name,
            "repo_commit": _repo_commit(repo_dir),
            "embed_model": DEFAULT_EMBED_MODEL,
            "dataset_path": str(dataset_path),
            "query_count": len(records),
        },
        "modes": mode_results,
        "comparison": build_comparison(mode_results),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-dir", default=".", help="Local repository to mine")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET), help="Known-answer query JSON")
    parser.add_argument("--modes", default="smart", help="Comma-separated: naive,smart,treesitter")
    parser.add_argument("--limit", type=int, help="Limit query count for smoke runs")
    parser.add_argument("--out", help="Write benchmark JSON to this path")
    parser.add_argument(
        "--validate-dataset",
        action="store_true",
        help="Validate expected_files against scanned corpus without embedding",
    )
    parser.add_argument(
        "--check-minilm-runtime-compatibility",
        action="store_true",
        help="Compare the installed offline MiniLM runtime with the public fixture",
    )
    args = parser.parse_args(argv)

    try:
        repo_dir = Path(args.repo_dir).expanduser().resolve()
        if args.check_minilm_runtime_compatibility:
            result = run_minilm_runtime_compatibility(repo_dir)
            print(
                "PASS MiniLM runtime compatibility: "
                f"fixture={result['fixture']} "
                f"model={result['model']} "
                f"texts={result['texts']} "
                f"dimensions={result['dimensions']}"
            )
            return 0
        dataset_path = Path(args.dataset).expanduser().resolve()
        records = load_dataset(dataset_path, args.limit)
        if args.validate_dataset:
            return validate_dataset(repo_dir, records)
        modes = normalize_modes(args.modes)
        report = run_benchmark(repo_dir, dataset_path, modes, args.limit)
        print_table(report["modes"])
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(f"\nWrote {out_path}")
        return 0
    except BenchError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if args.check_minilm_runtime_compatibility and os.environ.get("GITHUB_ACTIONS") == "true":
            print(_github_compatibility_annotation(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
