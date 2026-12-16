"""
test_cli_command_modules.py — Import contract tests for the cli_commands package.

Verifies:
  - mempalace_code.cli still exports the stable public symbols
  - Each command module can be imported without eagerly loading heavy runtime deps
  - Each expected command name maps to a callable handler in the owning module
  - python -m mempalace_code.cli does not emit the runpy RuntimeWarning (AC-1, AC-2)
"""

import json
import logging
import os
import runpy
import subprocess
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

import pytest

_RUNPY_WARNING = "RuntimeWarning: 'mempalace_code.cli' found in sys.modules"


def test_install_alias_cli_bounds_filesystem_errors(monkeypatch, capsys):
    from mempalace_code.cli_commands import alias

    def fail_install(*, target_dir=None):
        raise PermissionError("permission denied")

    monkeypatch.setattr(alias, "install_legacy_alias", fail_install)

    with pytest.raises(SystemExit) as exc_info:
        alias.cmd_install_alias(types.SimpleNamespace(target_dir="/unwritable"))

    assert exc_info.value.code == 1
    assert capsys.readouterr().err == "  Error: permission denied\n"


def test_no_runpy_warning_on_help():
    """AC-1: python -m mempalace_code.cli --help prints help and emits no runpy RuntimeWarning."""
    result = subprocess.run(
        [sys.executable, "-W", "error", "-m", "mempalace_code.cli", "--help"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"--help should exit 0; stderr={result.stderr!r}"
    assert _RUNPY_WARNING not in result.stderr, (
        f"runpy RuntimeWarning must be absent; stderr={result.stderr!r}"
    )
    assert "usage:" in result.stdout, "help output must contain 'usage:'"


def test_no_runpy_warning_on_unknown_command():
    """AC-2: python -m mempalace_code.cli <unknown> reports arg error only, no runpy warning."""
    result = subprocess.run(
        [sys.executable, "-W", "error", "-m", "mempalace_code.cli", "does-not-exist"],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0, "unknown command should exit non-zero"
    assert _RUNPY_WARNING not in result.stderr, (
        f"runpy RuntimeWarning must be absent; stderr={result.stderr!r}"
    )
    assert "invalid choice" in result.stderr or "error:" in result.stderr, (
        f"stderr must describe the invalid command; stderr={result.stderr!r}"
    )


def test_search_help_describes_semantic_verbatim_behavior():
    """Search help should not imply exact keyword search semantics."""
    result = subprocess.run(
        [sys.executable, "-m", "mempalace_code.cli", "search", "--help"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"search --help should exit 0; stderr={result.stderr!r}"
    assert "Semantic search" in result.stdout
    assert "verbatim stored text" in result.stdout
    assert "literal matches" in " ".join(result.stdout.split())
    assert "Unquoted prose uses semantic search" in " ".join(result.stdout.split())
    assert "literal_match" in result.stdout
    assert "exact_case" in result.stdout
    assert "provenance" in result.stdout
    assert "Find anything, exact words" not in result.stdout


def test_package_main_is_callable():
    """AC-3: import mempalace_code; mempalace_code.main must be callable for console-script compat."""
    import mempalace_code
    import mempalace_code.cli as cli

    assert callable(mempalace_code.main), "mempalace_code.main must be callable"
    assert mempalace_code.main is cli._one_shot_main


def test_one_shot_main_collects_after_return_and_system_exit(monkeypatch, capsys):
    import mempalace_code.cli as cli

    events = []
    result = object()

    def returning_main():
        events.append("main")
        print("normal output")
        return result

    monkeypatch.setattr(cli, "main", returning_main)
    monkeypatch.setattr(cli.gc, "collect", lambda: events.append("collect"))

    assert cli._one_shot_main() is result
    assert events == ["main", "collect"]

    events.clear()
    original_exit = SystemExit(17)

    def exiting_main():
        events.append("main")
        print("exit diagnostic", file=sys.stderr)
        raise original_exit

    monkeypatch.setattr(cli, "main", exiting_main)

    with pytest.raises(SystemExit) as exc_info:
        cli._one_shot_main()

    assert exc_info.value is original_exit
    assert events == ["main", "collect"]
    captured = capsys.readouterr()
    assert captured.out == "normal output\n"
    assert captured.err == "exit diagnostic\n"

    package_module_calls = []
    monkeypatch.setattr(cli, "_one_shot_main", lambda **kwargs: package_module_calls.append(kwargs))
    runpy.run_module("mempalace_code.__main__", run_name="__main__")
    # `python -m mempalace_code` names the command instead of reporting __main__.py.
    assert package_module_calls == [{"prog": "mempalace-code"}]


def test_direct_main_remains_reusable_without_process_shutdown(monkeypatch, capsys):
    import mempalace_code.cli as cli

    calls = []

    def agent_plugin(args):
        calls.append(args.agent_plugin_command)
        print("plugin-path")

    monkeypatch.setattr(cli, "cmd_agent_plugin", agent_plugin)
    monkeypatch.setattr(cli.gc, "collect", MagicMock())
    monkeypatch.setattr(sys, "argv", ["mempalace-code", "agent-plugin", "path"])

    assert cli.main() is None
    assert cli.main() is None
    assert calls == ["path", "path"]
    cli.gc.collect.assert_not_called()
    assert capsys.readouterr() == ("plugin-path\nplugin-path\n", "")


def test_cli_module_exports_stable_entry_points():
    """AC-1/INV-2: mempalace_code.cli must export main, main_alias, install_legacy_alias, fetch_model."""
    import mempalace_code.cli as cli

    assert callable(cli.main), "main must be callable"
    assert callable(cli.main_alias), "main_alias must be callable"
    assert callable(cli.install_legacy_alias), "install_legacy_alias must be callable"
    assert callable(cli.fetch_model), "fetch_model must be callable"


def test_cli_commands_package_importable():
    """Each command module in cli_commands must be importable."""
    modules = [
        "mempalace_code.cli_commands",
        "mempalace_code.cli_commands.common",
        "mempalace_code.cli_commands.alias",
        "mempalace_code.cli_commands.agent_plugin",
        "mempalace_code.cli_commands.model",
        "mempalace_code.cli_commands.ingest",
        "mempalace_code.cli_commands.query",
        "mempalace_code.cli_commands.maintenance",
        "mempalace_code.cli_commands.watch",
        "mempalace_code.cli_commands.backup_restore",
        "mempalace_code.cli_commands.diary",
        "mempalace_code.cli_commands.export_import",
    ]
    for mod_name in modules:
        mod = __import__(mod_name, fromlist=["_"])
        assert isinstance(mod, types.ModuleType), f"{mod_name} must be a module"


def test_no_eager_heavy_imports_on_cli_import():
    """INV-3: importing mempalace_code.cli must not pull in sentence_transformers, watchfiles, or lancedb."""
    heavy = {"sentence_transformers", "watchfiles", "lancedb"}

    # Record which heavy modules were present before the import
    already_loaded = heavy & set(sys.modules)

    # Re-importing after it's already in sys.modules is a no-op, so we need to
    # ensure we're checking that the import path itself doesn't drag them in.
    # The test is most useful when run in isolation; here we validate that the
    # module is importable AND that none of the heavy deps are newly added.
    pre_modules = set(sys.modules)
    import mempalace_code.cli  # noqa: F401 — import side effect is the test

    post_modules = set(sys.modules)
    newly_loaded = (post_modules - pre_modules) & heavy

    # Only fail for modules that were NOT already present before our import
    unexpected = newly_loaded - already_loaded
    assert not unexpected, f"importing mempalace_code.cli must not eagerly load: {unexpected}"


def test_alias_module_exports():
    """alias.py must export CANONICAL_CLI_COMMAND, LEGACY_CLI_ALIAS, install_legacy_alias, main_alias."""
    from mempalace_code.cli_commands import alias

    assert alias.CANONICAL_CLI_COMMAND == "mempalace-code"
    assert alias.LEGACY_CLI_ALIAS == "mempalace"
    assert callable(alias.install_legacy_alias)
    assert callable(alias.main_alias)
    assert callable(alias.cmd_install_alias)


def test_agent_plugin_module_exports():
    """agent_plugin.py must export cmd_agent_plugin."""
    from mempalace_code.cli_commands import agent_plugin

    assert callable(agent_plugin.cmd_agent_plugin)


def test_model_module_exports():
    """model.py must export fetch_model and cmd_fetch_model."""
    from mempalace_code.cli_commands import model

    assert callable(model.fetch_model)
    assert callable(model.cmd_fetch_model)


def test_ingest_module_exports():
    """ingest.py must export the expected handler functions."""
    from mempalace_code.cli_commands import ingest

    for name in (
        "cmd_init",
        "cmd_onboarding",
        "cmd_mine",
        "_resolve_spellcheck",
        "cmd_mine_all",
        "cmd_split",
        "cmd_status",
    ):
        assert callable(getattr(ingest, name)), f"ingest.{name} must be callable"


def test_query_module_exports():
    """query.py must export cmd_search, cmd_wakeup, cmd_compress."""
    from mempalace_code.cli_commands import query

    for name in ("cmd_search", "cmd_wakeup", "cmd_compress"):
        assert callable(getattr(query, name)), f"query.{name} must be callable"


def test_maintenance_module_exports():
    """maintenance.py must export cmd_health, cmd_cleanup, cmd_repair, cmd_migrate_storage."""
    from mempalace_code.cli_commands import maintenance

    for name in ("cmd_health", "cmd_cleanup", "cmd_repair", "cmd_migrate_storage"):
        assert callable(getattr(maintenance, name)), f"maintenance.{name} must be callable"


def test_watch_module_exports():
    """watch.py must export cmd_watch, cmd_watch_schedule, cmd_watch_status."""
    from mempalace_code.cli_commands import watch

    for name in ("cmd_watch", "cmd_watch_schedule", "cmd_watch_status"):
        assert callable(getattr(watch, name)), f"watch.{name} must be callable"


def test_backup_restore_module_exports():
    """backup_restore.py must export cmd_backup, cmd_backup_create, cmd_backup_list, cmd_restore."""
    from mempalace_code.cli_commands import backup_restore

    for name in (
        "cmd_backup",
        "cmd_backup_create",
        "cmd_backup_list",
        "cmd_backup_schedule",
        "cmd_restore",
    ):
        assert callable(getattr(backup_restore, name)), f"backup_restore.{name} must be callable"


def test_diary_module_exports():
    """diary.py must export cmd_diary_write and cmd_diary."""
    from mempalace_code.cli_commands import diary

    assert callable(diary.cmd_diary_write)
    assert callable(diary.cmd_diary)


def test_export_import_module_exports():
    """export_import.py must export cmd_export and cmd_import."""
    from mempalace_code.cli_commands import export_import

    assert callable(export_import.cmd_export)
    assert callable(export_import.cmd_import)


def test_install_legacy_alias_is_same_object_as_in_alias_module():
    """cli.install_legacy_alias must be the same function as alias.install_legacy_alias (no copy)."""
    import mempalace_code.cli as cli
    from mempalace_code.cli_commands import alias

    assert cli.install_legacy_alias is alias.install_legacy_alias


def test_fetch_model_is_same_object_as_in_model_module():
    """cli.fetch_model must be the same function as model.fetch_model (no copy)."""
    import mempalace_code.cli as cli
    from mempalace_code.cli_commands import model

    assert cli.fetch_model is model.fetch_model


def _write_fake_fastembed_layout(cache_dir: Path, *, provenance: bool) -> None:
    from mempalace_code.storage import (
        CANONICAL_EMBED_MODEL_REVISION,
        canonical_fastembed_provenance,
    )

    repository = cache_dir / "models--qdrant--all-MiniLM-L6-v2-onnx"
    refs = repository / "refs"
    refs.mkdir(parents=True, exist_ok=True)
    (refs / "main").write_text(CANONICAL_EMBED_MODEL_REVISION, encoding="utf-8")
    snapshot = repository / "snapshots" / CANONICAL_EMBED_MODEL_REVISION
    snapshot.mkdir(parents=True, exist_ok=True)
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
    if provenance:
        (cache_dir / ".mempalace-model.json").write_text(
            json.dumps(canonical_fastembed_provenance()), encoding="utf-8"
        )


def _install_fake_fetch_model(monkeypatch, calls, *, fail_local=False, fail_online=False):
    from mempalace_code import storage

    # The fakes simulate a reachable model host, so the suite-wide offline switches are off.
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.delenv("TRANSFORMERS_OFFLINE", raising=False)
    downloaded = False

    class FakeTokenizer:
        def __init__(self):
            self.padding = {
                "length": 128,
                "direction": "right",
                "pad_id": 0,
                "pad_type_id": 0,
                "pad_token": "[PAD]",
                "pad_to_multiple_of": None,
            }

        def enable_padding(self, **kwargs):
            self.padding = kwargs

    class FakeTextEmbedding:
        def __init__(self, **kwargs):
            calls.append(kwargs)
            if fail_local and kwargs.get("local_files_only") and not downloaded:
                raise RuntimeError("local model unavailable")
            self.model = types.SimpleNamespace(tokenizer=FakeTokenizer())

    def fake_pinned_download():
        # Recorded like an online-capable load so call sequences read load/download/load.
        nonlocal downloaded
        calls.append({"local_files_only": False})
        cache = storage.canonical_fastembed_cache_root()
        if fail_online:
            cache.mkdir(parents=True, exist_ok=True)
            (cache / "interrupted.bin").write_bytes(b"partial")
            raise RuntimeError("download interrupted")
        _write_fake_fastembed_layout(cache, provenance=False)
        downloaded = True

    class FakeSentenceTransformer:
        def __init__(self, model_name, **kwargs):
            calls.append((model_name, kwargs))
            if fail_local and kwargs.get("local_files_only"):
                raise RuntimeError("local model unavailable")

    monkeypatch.setitem(
        sys.modules,
        "fastembed",
        types.SimpleNamespace(TextEmbedding=FakeTextEmbedding),
    )
    monkeypatch.setattr(storage, "_download_pinned_canonical_snapshot", fake_pinned_download)
    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        types.SimpleNamespace(SentenceTransformer=FakeSentenceTransformer),
    )


def test_fetch_model_uses_cached_model_without_download(tmp_path, monkeypatch, capsys):
    """Cached fetch-model must not perform an online-capable load."""
    from mempalace_code.cli_commands import model
    from mempalace_code.storage import DEFAULT_EMBED_MODEL

    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    cache_dir = model._model_cache_dir(DEFAULT_EMBED_MODEL)
    assert cache_dir is not None
    _write_fake_fastembed_layout(cache_dir, provenance=True)

    calls = []
    _install_fake_fetch_model(monkeypatch, calls)

    model.fetch_model(DEFAULT_EMBED_MODEL)

    assert len(calls) == 1
    assert calls[0]["local_files_only"] is True
    assert calls[0]["providers"] == ["CPUExecutionProvider"]
    assert "trust_remote_code" not in calls[0]
    output = capsys.readouterr().out
    assert "already available locally" in output
    assert "Downloading model" not in output


def test_fetch_model_size_counts_symlinked_snapshot_blobs_once(tmp_path, monkeypatch, capsys):
    """HF snapshot symlinks point into blobs/, so the reported size must not double them."""
    from mempalace_code.cli_commands import model
    from mempalace_code.storage import CANONICAL_EMBED_MODEL_REVISION, DEFAULT_EMBED_MODEL

    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    cache_dir = model._model_cache_dir(DEFAULT_EMBED_MODEL)
    assert cache_dir is not None
    _write_fake_fastembed_layout(cache_dir, provenance=True)
    repository = cache_dir / "models--qdrant--all-MiniLM-L6-v2-onnx"
    blob = repository / "blobs" / "onnx-blob"
    blob.parent.mkdir()
    blob.write_bytes(b"\0" * (3 * 1024 * 1024))
    onnx = repository / "snapshots" / CANONICAL_EMBED_MODEL_REVISION / "model.onnx"
    onnx.unlink()
    onnx.symlink_to(Path("..") / ".." / "blobs" / "onnx-blob")
    _install_fake_fetch_model(monkeypatch, [])

    model.fetch_model(DEFAULT_EMBED_MODEL)

    assert "Size on disk: 3.0 MB" in capsys.readouterr().out


def test_fetch_model_downloads_after_local_cache_miss(tmp_path, monkeypatch, capsys):
    """Uncached fetch normalizes the downloaded cache before its local reload."""
    from mempalace_code.cli_commands import model
    from mempalace_code.storage import DEFAULT_EMBED_MODEL

    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    calls = []
    _install_fake_fetch_model(monkeypatch, calls, fail_local=True)

    model.fetch_model(DEFAULT_EMBED_MODEL)

    assert len(calls) == 2
    assert calls[0]["local_files_only"] is False
    assert calls[1]["local_files_only"] is True
    output = capsys.readouterr().out
    assert "Downloading model" in output
    assert "Waiting for model download" in output


def test_fetch_model_force_skips_local_probe(tmp_path, monkeypatch, capsys):
    """--force must re-download instead of accepting a local cached load."""
    from mempalace_code.cli_commands import model
    from mempalace_code.storage import DEFAULT_EMBED_MODEL

    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    calls = []
    _install_fake_fetch_model(monkeypatch, calls)

    model.fetch_model(DEFAULT_EMBED_MODEL, force=True)

    assert len(calls) == 2
    assert calls[0]["local_files_only"] is False
    assert calls[1]["local_files_only"] is True
    assert "Waiting for model download" in capsys.readouterr().out


def test_fetch_model_preserves_partial_cache_and_retry_is_idempotent(tmp_path, monkeypatch, capsys):
    from mempalace_code.cli_commands import model
    from mempalace_code.storage import DEFAULT_EMBED_MODEL, canonical_fastembed_cache_owned

    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    cache_dir = model._model_cache_dir(DEFAULT_EMBED_MODEL)
    assert cache_dir is not None
    cache_dir.mkdir(parents=True)
    (cache_dir / "original-partial.bin").write_bytes(b"original")
    calls = []
    _install_fake_fetch_model(monkeypatch, calls, fail_online=True)

    with pytest.raises(RuntimeError, match=r"Retry exactly: `mempalace-code fetch-model"):
        model.fetch_model(DEFAULT_EMBED_MODEL)
    first_output = capsys.readouterr().out
    assert "Preserved partial cache at:" in first_output
    # The failed download was made by fetch-model itself, so it is deleted, not kept.
    assert not cache_dir.exists()

    calls.clear()
    _install_fake_fetch_model(monkeypatch, calls)
    model.fetch_model(DEFAULT_EMBED_MODEL)

    preserved = sorted(cache_dir.parent.glob(f"{cache_dir.name}.quarantine-*"))
    assert len(preserved) == 1
    assert (preserved[0] / "original-partial.bin").exists()
    assert canonical_fastembed_cache_owned()
    assert "already available locally" not in capsys.readouterr().out


def test_fetch_model_existing_local_path_does_not_retry_online(tmp_path, monkeypatch):
    """An existing filesystem model path must not be interpreted as a remote repo fallback."""
    from mempalace_code.cli_commands import model

    model_path = tmp_path / "local-model"
    model_path.mkdir()
    calls = []
    _install_fake_fetch_model(monkeypatch, calls, fail_local=True)

    with pytest.raises(RuntimeError, match="local model unavailable"):
        model.fetch_model(str(model_path))

    assert calls == [(str(model_path), {"local_files_only": True})]


def test_quiet_hf_model_output_preserves_progress_and_suppresses_noise(capfd, monkeypatch):
    """Buffered progress survives while Python and fd-level loader noise stays hidden."""
    from mempalace_code.cli_commands import model

    logger = logging.getLogger("huggingface_hub")
    previous_level = logger.level
    logger.setLevel(logging.WARNING)
    buffered_stdout = os.fdopen(1, "w", buffering=4096, closefd=False)
    buffered_stderr = os.fdopen(2, "w", buffering=4096, closefd=False)
    try:
        with monkeypatch.context() as context:
            context.setattr(sys, "stdout", buffered_stdout)
            context.setattr(sys, "stderr", buffered_stderr)
            sys.stdout.write("Downloading\nWaiting for model download\n")
            sys.stderr.write("progress stderr\n")
            with model._quiet_hf_model_output():
                assert logger.level == logging.ERROR
                sys.stdout.write("python stdout noise\n")
                sys.stderr.write("python stderr noise\n")
                os.write(1, b"fd stdout noise\n")
                os.write(2, b"fd stderr noise\n")
            sys.stdout.write("Done\n")
            sys.stderr.write("restored stderr\n")
            sys.stdout.flush()
            sys.stderr.flush()
            os.write(1, b"restored stdout fd\n")
            os.write(2, b"restored stderr fd\n")
            assert logger.level == logging.WARNING
    finally:
        buffered_stdout.close()
        buffered_stderr.close()
        logger.setLevel(previous_level)

    captured = capfd.readouterr()
    assert captured.out == ("Downloading\nWaiting for model download\nDone\nrestored stdout fd\n")
    assert captured.err == "progress stderr\nrestored stderr\nrestored stderr fd\n"
    assert logger.level == previous_level


def test_quiet_hf_model_output_restores_state_after_loader_failure(capfd):
    """A loader exception remains observable after descriptors and logging are restored."""
    from mempalace_code.cli_commands import model

    logger = logging.getLogger("huggingface_hub")
    previous_level = logger.level
    logger.setLevel(logging.INFO)

    def load_model():
        with model._quiet_hf_model_output():
            os.write(1, b"hidden loader stdout\n")
            os.write(2, b"hidden loader stderr\n")
            raise RuntimeError("loader failed")

    try:
        with pytest.raises(RuntimeError, match="loader failed"):
            load_model()
        os.write(1, b"restored stdout\n")
        os.write(2, b"restored stderr\n")
        assert logger.level == logging.INFO
    finally:
        logger.setLevel(previous_level)

    captured = capfd.readouterr()
    assert captured.out == "restored stdout\n"
    assert captured.err == "restored stderr\n"


@pytest.mark.parametrize("stream_name", ["stdout", "stderr"])
@pytest.mark.parametrize("loader_fails", [False, True])
def test_quiet_hf_model_output_restores_state_after_cleanup_flush_failure(
    capfd, monkeypatch, stream_name, loader_fails
):
    """Cleanup restores state and preserves an active loader error over flush errors."""
    from mempalace_code.cli_commands import model

    logger = logging.getLogger("huggingface_hub")
    previous_level = logger.level
    logger.setLevel(logging.DEBUG)
    underlying_stream = getattr(sys, stream_name)
    stream = MagicMock(wraps=underlying_stream)
    flush_calls = 0

    def flush_stream():
        nonlocal flush_calls
        flush_calls += 1
        if flush_calls == 2:
            raise OSError("flush failed")
        underlying_stream.flush()

    stream.flush.side_effect = flush_stream

    def load_model():
        with model._quiet_hf_model_output():
            assert logger.level == logging.ERROR
            if loader_fails:
                raise RuntimeError("loader failed")

    try:
        with monkeypatch.context() as context:
            context.setattr(sys, stream_name, stream)
            expected_error = RuntimeError if loader_fails else OSError
            expected_message = "loader failed" if loader_fails else "flush failed"
            with pytest.raises(expected_error, match=expected_message):
                load_model()
            os.write(1, b"restored stdout\n")
            os.write(2, b"restored stderr\n")
            assert logger.level == logging.DEBUG
    finally:
        logger.setLevel(previous_level)

    captured = capfd.readouterr()
    assert captured.out == "restored stdout\n"
    assert captured.err == "restored stderr\n"


def test_main_alias_is_same_object_as_in_alias_module():
    """cli.main_alias must be the same function as alias.main_alias (no copy)."""
    import mempalace_code.cli as cli
    from mempalace_code.cli_commands import alias

    assert cli.main_alias is alias.main_alias


def test_dispatch_keys_cover_all_expected_commands():
    """Every expected CLI subcommand must map to a callable handler in its owning module.

    A missing or misnamed handler would cause a KeyError at dispatch time.
    """
    from mempalace_code.cli_commands import (
        agent_plugin,
        alias,
        backup_restore,
        diary,
        export_import,
        ingest,
        maintenance,
        model,
        query,
        watch,
        wing_migration,
    )

    expected: dict = {
        "init": ingest.cmd_init,
        "onboarding": ingest.cmd_onboarding,
        "mine": ingest.cmd_mine,
        "mine-all": ingest.cmd_mine_all,
        "watch": watch.cmd_watch,
        "split": ingest.cmd_split,
        "search": query.cmd_search,
        "compress": query.cmd_compress,
        "wake-up": query.cmd_wakeup,
        "migrate-storage": maintenance.cmd_migrate_storage,
        "health": maintenance.cmd_health,
        "cleanup": maintenance.cmd_cleanup,
        "repair": maintenance.cmd_repair,
        "status": ingest.cmd_status,
        "diary": diary.cmd_diary,
        "fetch-model": model.cmd_fetch_model,
        "install-alias": alias.cmd_install_alias,
        "agent-plugin": agent_plugin.cmd_agent_plugin,
        "backup": backup_restore.cmd_backup,
        "restore": backup_restore.cmd_restore,
        "export": export_import.cmd_export,
        "import": export_import.cmd_import,
        "wing-migration": wing_migration.cmd_wing_migration,
    }

    for cmd_name, handler in expected.items():
        assert callable(handler), f"Handler for '{cmd_name}' must be callable"


def test_readonly_non_search_inventory():
    """AC-5: key read-only non-search CLI callers use read_only=True; write/search paths are explicit exceptions."""
    from pathlib import Path

    base = Path(__file__).parent.parent / "mempalace_code"

    maintenance_src = (base / "cli_commands" / "maintenance.py").read_text()
    assert "read_only=True" in maintenance_src, "cmd_health must use read_only=True"
    assert "read_only=dry_run" in maintenance_src, "repair rollback must use read_only=dry_run"

    query_src = (base / "cli_commands" / "query.py").read_text()
    assert "read_only=True" in query_src, "cmd_read and cmd_compress must use read_only=True"
    assert "read_only=args.dry_run" not in query_src, (
        "cmd_compress never writes drawers, so it must not open a writable store for summaries"
    )

    export_src = (base / "cli_commands" / "export_import.py").read_text()
    assert "read_only=True" in export_src, "cmd_export must use read_only=True"

    backup_src = (base / "backup.py").read_text()
    assert "read_only=True" in backup_src, "create_backup must use read_only=True"

    write_src = (base / "mcp" / "tools" / "write.py").read_text()
    assert "create=True" in write_src, "MCP delete tools must call _get_store(create=True)"
