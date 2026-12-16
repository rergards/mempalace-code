"""Focused contract tests for the canonical FastEmbed runtime and cache owner."""

import json
import math
import os
import subprocess
import sys
import threading
import types
from array import array
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from mempalace_code.storage import (
    CANONICAL_EMBED_COMPATIBILITY_REVISION,
    CANONICAL_EMBED_MAX_LENGTH,
    CANONICAL_EMBED_MODEL,
    CANONICAL_EMBED_MODEL_REVISION,
    DEFAULT_EMBED_MODEL,
    LanceStore,
    _configure_canonical_fastembed_padding,
    _FastEmbedder,
    _search_threads,
    _write_canonical_provenance,
    canonical_fastembed_cache_owned,
    canonical_fastembed_cache_root,
    canonical_fastembed_provenance,
    canonical_fastembed_provenance_path,
    extra_install_command,
    is_canonical_embed_model,
    quarantine_unowned_canonical_fastembed_cache,
    remove_owned_canonical_fastembed_cache,
)


class _FakeTokenizer:
    def __init__(self, padding=None):
        self.padding = padding or {
            "length": 128,
            "direction": "right",
            "pad_id": 0,
            "pad_type_id": 0,
            "pad_token": "[PAD]",
            "pad_to_multiple_of": None,
        }
        self.enable_calls = []

    def enable_padding(self, **kwargs):
        self.enable_calls.append(kwargs)
        self.padding = dict(kwargs)


def _fake_fastembed_backend(tokenizer=None):
    return types.SimpleNamespace(
        model=types.SimpleNamespace(tokenizer=tokenizer or _FakeTokenizer())
    )


def _write_owned_provenance(root: Path) -> None:
    root.mkdir(parents=True)
    repository = root / "models--qdrant--all-MiniLM-L6-v2-onnx"
    snapshot = repository / "snapshots" / CANONICAL_EMBED_MODEL_REVISION
    snapshot.mkdir(parents=True)
    refs = repository / "refs"
    refs.mkdir()
    (refs / "main").write_text(CANONICAL_EMBED_MODEL_REVISION, encoding="utf-8")
    for name in (
        "config.json",
        "model.onnx",
        "special_tokens_map.json",
        "tokenizer.json",
        "tokenizer_config.json",
    ):
        (snapshot / name).write_bytes(b"fixture")
    (snapshot / "tokenizer_config.json").write_text(
        json.dumps({"max_length": 256, "model_max_length": 512}), encoding="utf-8"
    )
    canonical_fastembed_provenance_path().write_text(
        json.dumps(canonical_fastembed_provenance()), encoding="utf-8"
    )


def test_canonical_aliases_have_one_owner():
    assert is_canonical_embed_model(DEFAULT_EMBED_MODEL)
    assert is_canonical_embed_model(CANONICAL_EMBED_MODEL)
    assert not is_canonical_embed_model("all-mpnet-base-v2")


@pytest.mark.parametrize("for_search", [False, True])
def test_canonical_runtime_is_cpu_only_and_never_enables_remote_code(
    tmp_path, monkeypatch, for_search
):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    monkeypatch.setattr(os, "cpu_count", lambda: 32)
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: {2, 7}, raising=False)
    _write_owned_provenance(canonical_fastembed_cache_root())
    calls = []

    class FakeTextEmbedding:
        def __init__(self, **kwargs):
            calls.append(kwargs)
            self.model = _fake_fastembed_backend().model

        def embed(self, texts):
            return [[3.0, 4.0] + [0.0] * 382 for _ in texts]

    monkeypatch.setitem(
        sys.modules, "fastembed", types.SimpleNamespace(TextEmbedding=FakeTextEmbedding)
    )
    vectors = _FastEmbedder(local_files_only=True, for_search=for_search).compute_source_embeddings(
        ["one", "two"]
    )

    assert len(vectors) == 2
    assert len(vectors[0]) == 384
    assert sum(value * value for value in vectors[0]) == pytest.approx(1.0)
    assert calls == [
        {
            "model_name": CANONICAL_EMBED_MODEL,
            "cache_dir": str(canonical_fastembed_cache_root()),
            "providers": ["CPUExecutionProvider"],
            "cuda": False,
            "local_files_only": True,
            **({"threads": 2} if for_search else {}),
        }
    ]
    assert "trust_remote_code" not in calls[0]


@pytest.mark.parametrize(("count", "expected"), [(1, 1), (4, 4), (32, 8)])
def test_search_threads_respect_affinity_and_ceiling(monkeypatch, count, expected):
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: set(range(count)), raising=False)
    assert _search_threads() == expected


def test_search_threads_without_affinity(monkeypatch):
    monkeypatch.delattr(os, "sched_getaffinity", raising=False)
    monkeypatch.setattr(os, "process_cpu_count", lambda: 2, raising=False)
    monkeypatch.setattr(os, "cpu_count", lambda: 32)
    assert _search_threads() == 2
    monkeypatch.delattr(os, "process_cpu_count")
    assert _search_threads() == 8
    monkeypatch.setattr(os, "cpu_count", lambda: None)
    assert _search_threads() == 1


def test_search_threads_when_affinity_is_denied(monkeypatch):
    def denied(pid):
        raise OSError

    monkeypatch.setattr(os, "sched_getaffinity", denied, raising=False)
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    assert _search_threads() == 4


def test_search_thread_cap_preserves_real_onnx_vectors(monkeypatch):
    cache = os.environ.get("MEMPALACE_TEST_HF_HOME")
    if not cache:
        pytest.skip("set MEMPALACE_TEST_HF_HOME after mempalace-code fetch-model")
    monkeypatch.setenv("HF_HOME", cache)
    default = _FastEmbedder(local_files_only=True)
    capped = _FastEmbedder(local_files_only=True, for_search=True)
    for text in ("QueueWorker", "Ключ_東京", "how to deploy", "orbit " * 300):
        expected = default.compute_source_embeddings([text])[0]
        actual = capped.compute_source_embeddings([text])[0]
        assert len(actual) == len(expected) == 384
        assert actual == pytest.approx(expected, abs=1e-6)


def test_canonical_runtime_fixes_mixed_boundary_padding_before_one_batch(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    _write_owned_provenance(canonical_fastembed_cache_root())
    tokenizer = _FakeTokenizer()
    embedded_batches = []

    class FakeTextEmbedding:
        def __init__(self, **kwargs):
            self.model = _fake_fastembed_backend(tokenizer).model

        def embed(self, texts):
            texts = list(texts)
            embedded_batches.append(texts)
            encoded_lengths = [
                tokenizer.padding["length"] if len(text.split()) < 256 else 256 for text in texts
            ]
            if len(set(encoded_lengths)) != 1:
                raise ValueError("inhomogeneous shape")
            return [[3.0, 4.0] + [0.0] * 382 for _ in texts]

    monkeypatch.setitem(
        sys.modules, "fastembed", types.SimpleNamespace(TextEmbedding=FakeTextEmbedding)
    )
    short = "short input"
    long = " ".join(f"token-{index}" for index in range(300))

    vectors = _FastEmbedder(local_files_only=True).compute_source_embeddings([short, long])

    assert embedded_batches == [[short, long]]
    assert tokenizer.enable_calls == [
        {
            "length": CANONICAL_EMBED_MAX_LENGTH,
            "direction": "right",
            "pad_id": 0,
            "pad_type_id": 0,
            "pad_token": "[PAD]",
            "pad_to_multiple_of": None,
        }
    ]
    assert len(vectors) == 2
    assert all(len(vector) == 384 for vector in vectors)
    assert all(sum(value * value for value in vector) == pytest.approx(1.0) for vector in vectors)


@pytest.mark.parametrize("count", [0, 1, 8, 9, 128, 129])
def test_canonical_runtime_bounds_inference_and_preserves_order(count, monkeypatch):
    calls = []

    class Backend:
        def embed(self, texts):
            calls.append(list(texts))
            return [[float(text), 1.0] for text in texts]

    embedder = object.__new__(_FastEmbedder)
    monkeypatch.setattr(embedder, "_model", Backend(), raising=False)
    texts = [str(index) for index in range(count)]
    vectors = embedder.compute_source_embeddings(texts)

    assert all(0 < len(batch) <= 8 for batch in calls)
    assert [text for batch in calls for text in batch] == texts
    assert vectors == [
        [index / math.sqrt(index * index + 1), 1 / math.sqrt(index * index + 1)]
        for index in range(count)
    ]


def test_canonical_runtime_zero_vector_after_batch_boundary_still_refuses(monkeypatch):
    class Backend:
        def embed(self, texts):
            return [[0.0, 0.0] if text == "zero" else [3.0, 4.0] for text in texts]

    embedder = object.__new__(_FastEmbedder)
    monkeypatch.setattr(embedder, "_model", Backend(), raising=False)
    with pytest.raises(RuntimeError, match="zero-length embedding"):
        embedder.compute_source_embeddings(["valid"] * 8 + ["zero"])


def test_real_fastembed_large_batch_memory_from_prepared_cache(monkeypatch):
    cache = os.environ.get("MEMPALACE_TEST_HF_HOME")
    if not cache:
        pytest.skip("set MEMPALACE_TEST_HF_HOME after mempalace-code fetch-model")
    if sys.platform not in {"darwin", "linux"}:
        pytest.skip("peak process memory requires POSIX resource accounting")
    monkeypatch.setenv("HF_HOME", cache)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    script = """
import resource, sys
from mempalace_code.storage import _FastEmbedder

model = _FastEmbedder(local_files_only=True)
texts = [f'def example_{i}(value): return value + {i}' for i in range(128)]
vectors = model.compute_source_embeddings(texts)
assert len(vectors) == 128 and all(len(v) == 384 for v in vectors)

if sys.platform == "linux":
    # ru_maxrss can retain pytest's pre-exec peak. VmHWM starts at exec.
    with open("/proc/self/status") as status:
        peak = next(line for line in status if line.startswith("VmHWM:"))
    print(int(peak.split()[1]) * 1024)
else:
    print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
"""
    peak_bytes = subprocess.check_output(
        [sys.executable, "-c", script],
        cwd=Path(__file__).resolve().parent.parent,
        timeout=120,
    )
    assert int(peak_bytes) <= 640 * 1024 * 1024


@pytest.mark.parametrize(
    "backend",
    [
        types.SimpleNamespace(),
        types.SimpleNamespace(model=types.SimpleNamespace()),
        _fake_fastembed_backend(types.SimpleNamespace(padding=None)),
        _fake_fastembed_backend(
            types.SimpleNamespace(padding={}, enable_padding=lambda **kwargs: None)
        ),
    ],
)
def test_canonical_padding_fails_closed_for_incompatible_tokenizer(backend):
    with pytest.raises(RuntimeError, match="fetch-model --force"):
        _configure_canonical_fastembed_padding(backend)


def test_canonical_padding_rejects_metadata_changes():
    tokenizer = _FakeTokenizer()

    def change_metadata(**kwargs):
        tokenizer.padding = {**kwargs, "pad_id": 99}

    tokenizer.enable_padding = change_metadata

    with pytest.raises(RuntimeError, match="padding is incompatible"):
        _configure_canonical_fastembed_padding(_fake_fastembed_backend(tokenizer))


def test_owned_cache_constructor_failure_never_retries_online(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    _write_owned_provenance(canonical_fastembed_cache_root())
    calls = []

    class FakeTextEmbedding:
        def __init__(self, **kwargs):
            calls.append(kwargs)
            raise RuntimeError("load failed")

    monkeypatch.setitem(
        sys.modules, "fastembed", types.SimpleNamespace(TextEmbedding=FakeTextEmbedding)
    )

    with pytest.raises(RuntimeError, match="load failed"):
        _FastEmbedder(local_files_only=False)

    assert len(calls) == 1
    assert calls[0]["local_files_only"] is True


def test_missing_custom_extra_fails_before_lance_creation(tmp_path, monkeypatch):
    original_import = __import__("importlib").import_module

    def guarded_import(name, package=None):
        if name == "sentence_transformers":
            raise ImportError("optional dependency unavailable")
        return original_import(name, package)

    monkeypatch.setattr("mempalace_code.storage.importlib.import_module", guarded_import)
    palace = tmp_path / "palace"

    with pytest.raises(RuntimeError, match=r"custom-models") as exc_info:
        LanceStore(str(palace), embed_model="example/custom-model")

    assert extra_install_command("custom-models") in str(exc_info.value)
    assert not palace.exists()


def test_extra_install_command_targets_running_interpreter(tmp_path, monkeypatch):
    """The hint installs into this environment, not whichever python is first on PATH."""
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    monkeypatch.setattr(sys, "executable", "/opt/tools/mempalace code/bin/python")
    monkeypatch.setattr("mempalace_code.storage.__version__", "9.8.7")
    python = "'/opt/tools/mempalace code/bin/python'"

    monkeypatch.setattr("mempalace_code.storage.find_spec", lambda name: object())
    assert extra_install_command("custom-models") == (
        f"{python} -m pip install 'mempalace-code[custom-models]==9.8.7'"
    )

    # A uv venv has no pip module.
    monkeypatch.setattr("mempalace_code.storage.find_spec", lambda name: None)
    assert extra_install_command("watch") == (
        f"uv pip install --python {python} 'mempalace-code[watch]==9.8.7'"
    )


def test_extra_install_command_records_extra_in_uv_tool_receipt(tmp_path, monkeypatch):
    """uv tool upgrade drops packages its receipt does not list, so the hint extends the receipt."""
    # A tool in uv's default tool directory needs no UV_TOOL_DIR in the hint.
    prefix = tmp_path / "xdg" / "uv" / "tools" / "mempalace-code"
    prefix.mkdir(parents=True)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    monkeypatch.setattr(sys, "prefix", str(prefix))
    monkeypatch.setattr("mempalace_code.storage.__version__", "9.8.7")
    monkeypatch.setattr("mempalace_code.storage.find_spec", lambda name: None)
    receipt = prefix / "uv-receipt.toml"
    receipt.write_text(
        "[tool]\n"
        'requirements = [{ name = "mempalace-code", extras = ["watch"], specifier = "==9.8.7" }]\n',
        encoding="utf-8",
    )

    assert extra_install_command("custom-models") == (
        "uv tool install --force 'mempalace-code[custom-models,watch]==9.8.7'"
    )

    receipt.write_text('[tool]\nrequirements = [{ name = "mempalace-code" }]\n', encoding="utf-8")
    assert (
        extra_install_command("watch") == "uv tool install --force 'mempalace-code[watch]==9.8.7'"
    )

    # An extra added with `uv pip` is missing from the receipt but kept, as update apply keeps it.
    monkeypatch.setattr(
        "mempalace_code.storage.find_spec", lambda name: object() if name == "watchfiles" else None
    )
    assert extra_install_command("custom-models") == (
        "uv tool install --force 'mempalace-code[custom-models,watch]==9.8.7'"
    )


def test_force_cleanup_refuses_symlink_and_foreign_provenance(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    root = canonical_fastembed_cache_root()
    target = tmp_path / "foreign"
    target.mkdir()
    root.parent.mkdir(parents=True)
    root.symlink_to(target, target_is_directory=True)

    with pytest.raises(RuntimeError, match="Refusing to remove unowned"):
        remove_owned_canonical_fastembed_cache()
    assert target.exists()

    root.unlink()
    root.mkdir()
    canonical_fastembed_provenance_path().write_text("{}", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Refusing to remove unowned"):
        remove_owned_canonical_fastembed_cache()
    assert root.exists()


@pytest.mark.parametrize("hostile_component", ["provenance", "refs", "artifact"])
def test_owned_cache_rejects_hostile_nested_symlinks(tmp_path, monkeypatch, hostile_component):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    root = canonical_fastembed_cache_root()
    _write_owned_provenance(root)
    foreign = tmp_path / "foreign"
    foreign.mkdir()

    if hostile_component == "provenance":
        path = canonical_fastembed_provenance_path()
        replacement = foreign / "provenance.json"
        replacement.write_text(json.dumps(canonical_fastembed_provenance()), encoding="utf-8")
    elif hostile_component == "refs":
        path = root / "models--qdrant--all-MiniLM-L6-v2-onnx" / "refs"
        replacement = foreign / "refs"
        replacement.mkdir()
        (replacement / "main").write_text(CANONICAL_EMBED_MODEL_REVISION, encoding="utf-8")
    else:
        path = (
            root
            / "models--qdrant--all-MiniLM-L6-v2-onnx"
            / "snapshots"
            / CANONICAL_EMBED_MODEL_REVISION
            / "model.onnx"
        )
        replacement = foreign / "model.onnx"
        replacement.write_bytes(b"foreign")
    if path.is_dir():
        (path / "main").unlink()
        path.rmdir()
    else:
        path.unlink()
    path.symlink_to(replacement, target_is_directory=replacement.is_dir())

    assert not canonical_fastembed_cache_owned()
    with pytest.raises(RuntimeError, match="not owned"):
        _FastEmbedder(local_files_only=True)
    with pytest.raises(RuntimeError, match="not owned"):
        _FastEmbedder(local_files_only=False)
    with pytest.raises(RuntimeError, match="Refusing to remove unowned"):
        remove_owned_canonical_fastembed_cache()
    assert replacement.exists()


def test_provenance_write_refuses_hostile_temporary_symlink(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    root = canonical_fastembed_cache_root()
    _write_owned_provenance(root)
    canonical_fastembed_provenance_path().unlink()
    nonce = "hostile"
    monkeypatch.setattr(
        "mempalace_code.storage.uuid.uuid4", lambda: types.SimpleNamespace(hex=nonce)
    )
    sentinel = tmp_path / "external-sentinel"
    expected = b"external\x00\xffsentinel"
    sentinel.write_bytes(expected)
    provenance = canonical_fastembed_provenance_path()
    temporary = provenance.with_name(f"{provenance.name}.{nonce}.tmp")
    temporary.symlink_to(sentinel)

    with pytest.raises(FileExistsError):
        _write_canonical_provenance()

    assert sentinel.read_bytes() == expected
    assert not canonical_fastembed_provenance_path().exists()
    assert not canonical_fastembed_cache_owned()


def test_concurrent_provenance_writers_use_distinct_temporaries(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    root = canonical_fastembed_cache_root()
    _write_owned_provenance(root)
    barrier = threading.Barrier(2)
    real_open = os.open

    def synchronized_open(path, flags, mode=0o777):
        barrier.wait(timeout=5)
        return real_open(path, flags, mode)

    monkeypatch.setattr("mempalace_code.storage.os.open", synchronized_open)
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(_write_canonical_provenance) for _ in range(2)]
        for future in futures:
            future.result(timeout=10)

    assert canonical_fastembed_cache_owned()
    assert list(root.glob(".mempalace-model.json.*.tmp")) == []


def test_owned_cache_rejects_unpinned_refs_main(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    root = canonical_fastembed_cache_root()
    _write_owned_provenance(root)
    (root / "models--qdrant--all-MiniLM-L6-v2-onnx" / "refs" / "main").write_text(
        "0" * 40, encoding="utf-8"
    )

    assert not canonical_fastembed_cache_owned()
    with pytest.raises(RuntimeError, match="not owned"):
        _FastEmbedder(local_files_only=True)
    with pytest.raises(RuntimeError, match="Refusing to remove unowned"):
        remove_owned_canonical_fastembed_cache()


def test_owned_cache_rejects_tokenizer_length_drift_offline_and_force(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    root = canonical_fastembed_cache_root()
    _write_owned_provenance(root)
    tokenizer_config = (
        root
        / "models--qdrant--all-MiniLM-L6-v2-onnx"
        / "snapshots"
        / CANONICAL_EMBED_MODEL_REVISION
        / "tokenizer_config.json"
    )
    tokenizer_config.write_text(
        json.dumps({"max_length": 128, "model_max_length": 512}), encoding="utf-8"
    )

    assert not canonical_fastembed_cache_owned()
    with pytest.raises(RuntimeError, match="not owned"):
        _FastEmbedder(local_files_only=True)
    with pytest.raises(RuntimeError, match="Refusing to remove unowned"):
        remove_owned_canonical_fastembed_cache()


def test_online_download_normalizes_then_reloads_before_embedding(tmp_path, monkeypatch):
    from mempalace_code import storage

    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    calls = []
    embedded_by = []

    def fake_pinned_download():
        calls.append({"download": True})
        root = canonical_fastembed_cache_root()
        _write_owned_provenance(root)
        tokenizer_config = (
            root
            / "models--qdrant--all-MiniLM-L6-v2-onnx"
            / "snapshots"
            / CANONICAL_EMBED_MODEL_REVISION
            / "tokenizer_config.json"
        )
        tokenizer_config.write_text(
            json.dumps({"max_length": 128, "model_max_length": 512}), encoding="utf-8"
        )

    class FakeTextEmbedding:
        def __init__(self, **kwargs):
            self.call_index = len(calls)
            calls.append(kwargs)
            self.model = _fake_fastembed_backend().model

        def embed(self, texts):
            embedded_by.append(self.call_index)
            return [[1.0] + [0.0] * 383 for _ in texts]

    monkeypatch.setitem(
        sys.modules, "fastembed", types.SimpleNamespace(TextEmbedding=FakeTextEmbedding)
    )
    monkeypatch.setattr(storage, "_download_pinned_canonical_snapshot", fake_pinned_download)
    vector = _FastEmbedder(local_files_only=False).compute_source_embeddings(["fixture"])[0]

    # The pinned download runs first; FastEmbed itself only ever loads local files.
    assert calls[0] == {"download": True}
    assert calls[1]["local_files_only"] is True
    assert embedded_by == [1]
    assert vector[0] == 1.0
    tokenizer_config = (
        canonical_fastembed_cache_root()
        / "models--qdrant--all-MiniLM-L6-v2-onnx"
        / "snapshots"
        / CANONICAL_EMBED_MODEL_REVISION
        / "tokenizer_config.json"
    )
    assert json.loads(tokenizer_config.read_text(encoding="utf-8"))["max_length"] == 256
    assert canonical_fastembed_cache_owned()


def test_sequence_length_contract_is_sourced_from_former_runtime_fixture():
    fixture_path = (
        Path(__file__).resolve().parent.parent
        / "benchmarks"
        / "minilm_runtime_compatibility_fixture.json"
    )
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))

    assert fixture["model"]["max_sequence_length"] == CANONICAL_EMBED_MAX_LENGTH
    assert fixture["model"]["revision"] == CANONICAL_EMBED_COMPATIBILITY_REVISION


def test_force_cleanup_atomically_removes_only_owned_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    root = canonical_fastembed_cache_root()
    _write_owned_provenance(root)

    assert remove_owned_canonical_fastembed_cache() is True
    assert not root.exists()
    assert not list(root.parent.glob(f".{root.name}.delete-*"))


def test_partial_cache_is_atomically_quarantined_without_deletion(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    root = canonical_fastembed_cache_root()
    root.mkdir(parents=True)
    marker = root / "interrupted-download.bin"
    marker.write_bytes(b"preserve me")

    quarantine = quarantine_unowned_canonical_fastembed_cache()

    assert quarantine is not None
    assert not root.exists()
    assert quarantine.parent == root.parent
    assert (quarantine / marker.name).read_bytes() == b"preserve me"
    assert quarantine_unowned_canonical_fastembed_cache() is None


def test_real_default_fastembed_runtime_from_prepared_cache(monkeypatch):
    """Direct evidence: execute FastEmbed itself when the qualification cache is supplied."""
    cache = os.environ.get("MEMPALACE_TEST_HF_HOME")
    if not cache:
        pytest.skip("set MEMPALACE_TEST_HF_HOME after mempalace-code fetch-model")
    monkeypatch.setenv("HF_HOME", cache)
    assert canonical_fastembed_cache_owned()

    vectors = _FastEmbedder(local_files_only=True).compute_source_embeddings(
        [
            "MemPalace stores exact project context.",
            " ".join(f"mixed-boundary-token-{index}" for index in range(300)),
        ]
    )
    assert len(vectors) == 2
    assert all(len(vector) == 384 for vector in vectors)
    assert all(
        sum(value * value for value in vector) == pytest.approx(1.0, abs=1e-6) for vector in vectors
    )


def test_direct_cli_mines_mixed_length_batch_from_prepared_cache(tmp_path, monkeypatch):
    cache = os.environ.get("MEMPALACE_TEST_HF_HOME")
    if not cache:
        pytest.skip("set MEMPALACE_TEST_HF_HOME after mempalace-code fetch-model")
    monkeypatch.setenv("HF_HOME", cache)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    project = tmp_path / "mixed-project"
    project.mkdir()
    (project / "short.md").write_text(
        " ".join(f"short-padding-token-{index}" for index in range(40)) + "\n",
        encoding="utf-8",
    )
    (project / "long.md").write_text(
        " ".join(f"mixed-boundary-token-{index}" for index in range(300)) + "\n",
        encoding="utf-8",
    )
    palace = tmp_path / "palace"
    executable = Path(sys.executable).with_name("mempalace-code")
    assert executable.is_file()
    environment = os.environ.copy()
    initialized = subprocess.run(
        [
            str(executable),
            "--palace",
            str(palace),
            "init",
            str(project),
            "--skip-model-download",
        ],
        capture_output=True,
        text=True,
        env=environment,
        timeout=120,
    )
    assert initialized.returncode == 0, initialized.stdout + initialized.stderr

    completed = subprocess.run(
        [str(executable), "--palace", str(palace), "mine", str(project), "--wing", "mixed"],
        capture_output=True,
        text=True,
        env=environment,
        timeout=120,
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr
    rows = [row for batch in LanceStore(str(palace)).iter_all() for row in batch]
    assert {Path(str(row["source_file"])).name for row in rows} == {"short.md", "long.md"}
    assert {row["wing"] for row in rows} == {"mixed"}
    # The single long line exceeds the 4,000-character hard split, so it is stored as
    # several verbatim pieces that all point at line 1.
    long_rows = sorted(
        (row for row in rows if Path(str(row["source_file"])).name == "long.md"),
        key=lambda row: row["chunk_index"],
    )
    assert len(long_rows) > 1
    assert all(len(row["text"]) <= 4000 and row["line_start"] == 1 for row in long_rows)
    assert "".join(row["text"] for row in long_rows) == (project / "long.md").read_text().strip()


def test_cli_mine_without_model_cache_prints_recovery_not_traceback(tmp_path):
    """Offline mining with no owned cache exits 1 with the fetch-model recovery only."""
    project = tmp_path / "project"
    project.mkdir()
    (project / "notes.md").write_text(
        " ".join(f"offline-token-{index}" for index in range(80)) + "\n", encoding="utf-8"
    )
    cli = [sys.executable, "-m", "mempalace_code.cli", "--palace", str(tmp_path / "palace")]
    environment = {
        **os.environ,
        "HF_HOME": str(tmp_path / "empty-hf"),
        "HF_HUB_OFFLINE": "1",
        "MEMPALACE_VERSION_CHECK": "0",
    }
    initialized = subprocess.run(
        [*cli, "init", str(project), "--skip-model-download"],
        capture_output=True,
        text=True,
        env=environment,
        timeout=120,
    )
    assert initialized.returncode == 0, initialized.stdout + initialized.stderr

    completed = subprocess.run(
        [*cli, "mine", str(project)],
        capture_output=True,
        text=True,
        env=environment,
        timeout=120,
    )

    assert completed.returncode == 1
    assert "Traceback" not in completed.stderr
    assert completed.stderr.endswith(
        "Run `mempalace-code fetch-model` while online, then retry offline.\n"
    )
    assert "Error: Canonical FastEmbed cache is not owned:" in completed.stderr


def test_real_fastembed_matches_former_runtime_fixture(monkeypatch):
    """Compatibility evidence is derived from the committed former-runtime vectors."""
    cache = os.environ.get("MEMPALACE_TEST_HF_HOME")
    if not cache:
        pytest.skip("set MEMPALACE_TEST_HF_HOME after mempalace-code fetch-model")
    monkeypatch.setenv("HF_HOME", cache)
    fixture_path = (
        Path(__file__).resolve().parent.parent
        / "benchmarks"
        / "minilm_runtime_compatibility_fixture.json"
    )
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    former = fixture["former_vectors"]
    embedder = _FastEmbedder(local_files_only=True)
    current = embedder.compute_source_embeddings(fixture["texts"])

    def cosine(left, right):
        return sum(a * b for a, b in zip(left, right)) / (
            math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
        )

    paired = [cosine(left, right) for left, right in zip(former, current)]
    assert min(paired) >= fixture["compatibility"]["minimum_paired_cosine"]
    maximum_delta = max(
        abs(cosine(former[i], former[j]) - cosine(current[i], current[j]))
        for i in range(len(current))
        for j in range(len(current))
    )
    assert maximum_delta <= fixture["compatibility"]["maximum_similarity_matrix_delta"]
    current_order = [
        [
            j
            for j in sorted(range(len(current)), key=lambda j: (-cosine(current[i], current[j]), j))
            if j != i
        ]
        for i in range(len(current))
    ]
    assert current_order == fixture["compatibility"]["neighbor_order"]

    # Cross inference boundaries against independent former-runtime vectors,
    # including repeated texts whose positions must remain unchanged.
    chunked = embedder.compute_source_embeddings(fixture["texts"] * 4)
    assert len(chunked) == len(former) * 4
    assert all(
        cosine(reference, vector) >= fixture["compatibility"]["minimum_paired_cosine"]
        for reference, vector in zip(former * 4, chunked)
    )


def test_real_cache_searches_and_appends_to_former_vector_palace_without_reindex(
    tmp_path, monkeypatch
):
    """An existing 384d former-runtime row remains byte-stable across search and append."""
    cache = os.environ.get("MEMPALACE_TEST_HF_HOME")
    if not cache:
        pytest.skip("set MEMPALACE_TEST_HF_HOME after mempalace-code fetch-model")
    monkeypatch.setenv("HF_HOME", cache)
    fixture_path = (
        Path(__file__).resolve().parent.parent
        / "benchmarks"
        / "minilm_runtime_compatibility_fixture.json"
    )
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    former_vector = fixture["former_vectors"][0]
    former_bytes = array("f", former_vector).tobytes()

    palace = tmp_path / "old-palace"
    initial = LanceStore(str(palace))
    table = initial._require_table()
    row = initial._meta_defaults({"wing": "decisions", "room": "compatibility"})
    row.update({"id": "former-row", "text": fixture["texts"][0], "vector": former_vector})
    table.add([row])

    reopened = LanceStore(str(palace))
    real = _FastEmbedder(local_files_only=True)
    embedded_texts: list[str] = []

    class CountingEmbedder:
        def ndims(self):
            return real.ndims()

        def compute_source_embeddings(self, texts):
            embedded_texts.extend(texts)
            return real.compute_source_embeddings(texts)

    reopened._embedder = CountingEmbedder()
    results = reopened.query([fixture["texts"][0]], n_results=1, include=["documents"])
    assert results["ids"] == [["former-row"]]
    reopened.add(
        ["current-row"],
        [fixture["texts"][1]],
        [{"wing": "decisions", "room": "compatibility"}],
    )

    rows = {row["id"]: row for batch in reopened.iter_all(include_vectors=True) for row in batch}
    assert set(rows) == {"former-row", "current-row"}
    assert array("f", rows["former-row"]["vector"]).tobytes() == former_bytes
    assert reopened._require_table().schema.field("vector").type.list_size == 384
    assert embedded_texts == [fixture["texts"][0], fixture["texts"][1]]
