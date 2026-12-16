"""
test_onboarding.py — Safety boundary tests for onboarding under degraded input.

Uses subprocess to exercise the real CLI entry point with controlled stdin,
and unit tests with monkeypatched input for fast isolated checks.
"""

from __future__ import annotations

import errno
import os
import stat
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest

from mempalace_code.onboarding import (
    _AbortOnboarding,
    _ask_mode,
    _run_onboarding_inner,
    _yn,
    quick_setup,
    run_onboarding,
)
from scripts.release_install_metadata_smoke import python_runtime_library_env

# ─────────────────────────────────────────────────────────────────────────────
# Subprocess helpers
# ─────────────────────────────────────────────────────────────────────────────


def _run_onboarding_subprocess(
    stdin_text: str,
    home: Path,
    project_dir: Path,
    timeout: int = 10,
) -> subprocess.CompletedProcess:
    """Run mempalace-code onboarding as a subprocess with given stdin bytes."""
    return subprocess.run(
        [sys.executable, "-m", "mempalace_code", "onboarding", str(project_dir)],
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        env={"HOME": str(home), "PATH": _path_env(), **python_runtime_library_env()},
    )


def _path_env() -> str:
    import os

    return os.environ.get("PATH", "/usr/bin:/bin")


def _no_traceback(result: subprocess.CompletedProcess) -> None:
    """Assert no Python traceback appears in stderr or stdout."""
    combined = result.stdout + result.stderr
    assert "Traceback (most recent call last)" not in combined, (
        f"Unexpected traceback:\nstdout={result.stdout!r}\nstderr={result.stderr!r}"
    )


def _assert_no_residue(home: Path) -> None:
    """Assert that no onboarding output files were written under home/.mempalace."""
    mempalace = home / ".mempalace"
    assert not (mempalace / "entity_registry.json").exists(), (
        "entity_registry.json written on abort"
    )
    assert not (mempalace / "aaak_entities.md").exists(), "aaak_entities.md written on abort"
    assert not (mempalace / "critical_facts.md").exists(), "critical_facts.md written on abort"


# ─────────────────────────────────────────────────────────────────────────────
# AC-1: Empty stdin exits cleanly without traceback
# ─────────────────────────────────────────────────────────────────────────────


def test_empty_stdin_exits_cleanly(tmp_path):
    project_dir = tmp_path / "proj"
    project_dir.mkdir()

    result = _run_onboarding_subprocess("", home=tmp_path, project_dir=project_dir)

    _no_traceback(result)
    assert result.returncode != 0, f"expected non-zero exit on abort, got {result.returncode}"
    combined = result.stdout + result.stderr
    assert "aborted" in combined.lower(), f"expected abort message, got: {combined!r}"
    _assert_no_residue(tmp_path)


# ─────────────────────────────────────────────────────────────────────────────
# AC-2: Invalid mode input then EOF exits cleanly
# ─────────────────────────────────────────────────────────────────────────────


def test_invalid_mode_then_eof_exits_cleanly(tmp_path):
    project_dir = tmp_path / "proj"
    project_dir.mkdir()

    # One invalid choice, then stdin closes (EOF on next read)
    stdin = "bad\n"
    result = _run_onboarding_subprocess(stdin, home=tmp_path, project_dir=project_dir)

    _no_traceback(result)
    assert result.returncode != 0, f"expected non-zero exit on abort, got {result.returncode}"
    assert "aborted" in (result.stdout + result.stderr).lower()
    _assert_no_residue(tmp_path)


# ─────────────────────────────────────────────────────────────────────────────
# AC-3: KeyboardInterrupt at mode prompt aborts cleanly (unit test)
# ─────────────────────────────────────────────────────────────────────────────


def test_keyboard_interrupt_aborts_cleanly(tmp_path):
    """Injecting KeyboardInterrupt at mode selection aborts without traceback."""
    call_count = [0]

    def _interrupt_on_first(prompt=""):
        call_count[0] += 1
        if call_count[0] == 1:
            raise KeyboardInterrupt
        return ""

    with patch("mempalace_code.onboarding.input", side_effect=_interrupt_on_first):
        result = run_onboarding(directory=str(tmp_path), config_dir=tmp_path)

    assert result is None, "expected None on abort"
    assert not (tmp_path / "entity_registry.json").exists(), "entity_registry.json written on abort"
    assert not (tmp_path / "aaak_entities.md").exists(), "aaak_entities.md written on abort"
    assert not (tmp_path / "critical_facts.md").exists(), "critical_facts.md written on abort"


# ─────────────────────────────────────────────────────────────────────────────
# AC-4: Yes/no bounded retry exhaustion fails safely
# ─────────────────────────────────────────────────────────────────────────────


def test_yn_retry_exhaustion_raises_abort():
    """After _MAX_RETRIES ambiguous inputs, _yn raises _AbortOnboarding."""
    inputs = iter(["maybe", "dunno", "idk"])
    with patch("mempalace_code.onboarding.input", side_effect=lambda _: next(inputs)):
        with pytest.raises(_AbortOnboarding):
            _yn("Do something?", default="n")


def test_yn_accepts_explicit_yes():
    with patch("mempalace_code.onboarding.input", return_value="yes"):
        assert _yn("Do something?", default="n") is True


def test_yn_accepts_explicit_no():
    with patch("mempalace_code.onboarding.input", return_value="no"):
        assert _yn("Do something?", default="y") is False


def test_yn_empty_uses_default_n():
    with patch("mempalace_code.onboarding.input", return_value=""):
        assert _yn("Do something?", default="n") is False


def test_yn_empty_uses_default_y():
    with patch("mempalace_code.onboarding.input", return_value=""):
        assert _yn("Do something?", default="y") is True


def test_yn_rejects_prefix_y_only():
    """'yesterday' must not count as yes — only explicit 'y' or 'yes'."""
    inputs = iter(["yesterday", "y"])
    with patch("mempalace_code.onboarding.input", side_effect=lambda _: next(inputs)):
        result = _yn("Do something?", default="n")
    assert result is True  # second input was valid "y"


# ─────────────────────────────────────────────────────────────────────────────
# AC-5: Local file scanning defaults to No
# ─────────────────────────────────────────────────────────────────────────────


def test_scan_defaults_no_on_empty_answer(tmp_path):
    """Pressing enter at the scan prompt (empty input) must NOT trigger scanning."""
    (tmp_path / "proj").mkdir(exist_ok=True)

    # Empty answer at the scan yn prompt → default No → scan not called
    inputs_iter = iter(["1", "", "", "", ""])

    def fake_input(prompt=""):
        try:
            return next(inputs_iter)
        except StopIteration:
            raise EOFError from None

    with (
        patch("mempalace_code.onboarding.input", side_effect=fake_input),
        patch("mempalace_code.onboarding.scan_for_detection") as mock_scan,
    ):
        run_onboarding(directory=str(tmp_path), config_dir=tmp_path)

    mock_scan.assert_not_called()


def test_scan_explicit_yes_triggers_scan(tmp_path):
    """Typing 'yes' at the scan prompt must call scan_for_detection."""
    (tmp_path / "proj").mkdir(exist_ok=True)

    inputs_iter = iter(["1", "", "", "", "yes", str(tmp_path)])

    def fake_input(prompt=""):
        try:
            return next(inputs_iter)
        except StopIteration:
            raise EOFError from None

    with (
        patch("mempalace_code.onboarding.input", side_effect=fake_input),
        patch("mempalace_code.onboarding.scan_for_detection", return_value=[]) as mock_scan,
    ):
        run_onboarding(directory=str(tmp_path), config_dir=tmp_path)

    mock_scan.assert_called_once()


# ─────────────────────────────────────────────────────────────────────────────
# AC-6: Safe rerun — no duplicate registry entries
# ─────────────────────────────────────────────────────────────────────────────


def test_safe_rerun_no_duplicate_people(tmp_path):
    """Identical rerun: one entry per person. Changed rerun: updates relationship/context."""
    people = [{"name": "Alice", "relationship": "colleague", "context": "work"}]
    reg = quick_setup("work", people, projects=["Lantern"], config_dir=tmp_path)
    assert "Alice" in reg.people
    assert reg.projects == ["Lantern"]

    # Identical rerun — one entry, same data
    reg2 = quick_setup("work", people, projects=["Lantern"], config_dir=tmp_path)
    assert list(reg2.people.keys()).count("Alice") == 1
    assert reg2.people["Alice"]["relationship"] == "colleague"

    # Changed rerun — relationship/context must update, not be preserved from original
    people_changed = [{"name": "Alice", "relationship": "partner", "context": "personal"}]
    reg3 = quick_setup("work", people_changed, projects=["Lantern"], config_dir=tmp_path)
    assert list(reg3.people.keys()).count("Alice") == 1
    assert reg3.people["Alice"]["relationship"] == "partner"
    assert reg3.people["Alice"]["contexts"] == ["personal"]


def test_safe_rerun_no_duplicate_projects(tmp_path):
    """Identical rerun: no duplicates. Changed rerun: list replaced, stale projects removed."""
    reg = quick_setup("work", [], projects=["ProjectA", "ProjectB"], config_dir=tmp_path)
    assert reg.projects.count("ProjectA") == 1

    # Identical rerun — no duplicates
    reg2 = quick_setup("work", [], projects=["ProjectA", "ProjectB"], config_dir=tmp_path)
    assert reg2.projects.count("ProjectA") == 1
    assert reg2.projects.count("ProjectB") == 1

    # Changed rerun — ProjectB removed, ProjectC added; ProjectB must not survive
    reg3 = quick_setup("work", [], projects=["ProjectA", "ProjectC"], config_dir=tmp_path)
    assert "ProjectA" in reg3.projects
    assert "ProjectC" in reg3.projects
    assert "ProjectB" not in reg3.projects


def test_write_failure_restores_all_prior_onboarding_files(tmp_path):
    people = [{"name": "Alice", "relationship": "colleague", "context": "work"}]
    quick_setup("work", people, projects=["OldProject"], config_dir=tmp_path)
    paths = {
        "registry": tmp_path / "entity_registry.json",
        "aaak": tmp_path / "aaak_entities.md",
        "facts": tmp_path / "critical_facts.md",
    }
    paths["aaak"].write_text("old aaak", encoding="utf-8")
    paths["facts"].write_text("old facts", encoding="utf-8")
    before = {name: path.read_bytes() for name, path in paths.items()}

    from mempalace_code.room_detector_local import write_regular_destination as real_write

    failed = False

    def fail_once(destination, content):
        nonlocal failed
        if destination.name == "critical_facts.md" and not failed:
            failed = True
            raise OSError("simulated facts write failure")
        return real_write(destination, content)

    with (
        patch("mempalace_code.onboarding._ask_mode", return_value="personal"),
        patch("mempalace_code.onboarding._ask_people", return_value=(people, {})),
        patch("mempalace_code.onboarding._ask_projects", return_value=["NewProject"]),
        patch("mempalace_code.onboarding._ask_wings", return_value=["notes"]),
        patch("mempalace_code.onboarding._warn_ambiguous", return_value=[]),
        patch(
            "mempalace_code.room_detector_local.write_regular_destination", side_effect=fail_once
        ),
    ):
        with pytest.raises(OSError, match="simulated facts write failure"):
            _run_onboarding_inner(str(tmp_path), tmp_path, auto_detect=False)

    assert {name: path.read_bytes() for name, path in paths.items()} == before


def _destination_state(paths):
    return {
        path: (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
        for path in paths
        if os.path.lexists(path)
    }


@contextmanager
def _fail_publication(paths, target, *, after):
    """Fail once on either side of a real replace and trace changes, including rollback."""
    real_replace, real_unlink = os.replace, Path.unlink
    changes = []
    failed = False

    def replace(source, destination):
        nonlocal failed
        inject = destination == target and not failed
        if not inject or after:
            real_replace(source, destination)
            if destination in paths:
                changes.append(destination)
        if inject:
            failed = True
            raise OSError("injected publication failure")

    def unlink(path, **kwargs):
        real_unlink(path, **kwargs)
        if path in paths:
            changes.append(path)

    with patch("os.replace", replace), patch.object(Path, "unlink", unlink):
        yield changes


@pytest.mark.parametrize("denied", [False, True])
def test_rollback_sets_saved_group_before_granting_read_access(tmp_path, denied):
    from mempalace_code.room_detector_local import (
        restore_regular_destinations,
        snapshot_regular_destinations,
    )

    path = tmp_path / "entity_registry.json"
    content = "{}".encode("utf-16")
    path.write_bytes(content)
    path.chmod(0o640)
    group = path.stat().st_gid
    real_fstat = os.fstat

    def temp_stat(fd):
        info = real_fstat(fd)
        if set_group.called or (path.exists() and os.path.samestat(info, path.stat())):
            return info
        # A new temporary file can inherit a different primary group.
        fields = list(info)
        fields[stat.ST_GID] = group + 1
        return os.stat_result(fields)

    def check_group(fd, uid, gid):
        assert (uid, gid) == (-1, group)
        assert not real_fstat(fd).st_mode & stat.S_IRWXG
        if denied:
            raise PermissionError(errno.EPERM, "group assignment denied")

    with (
        patch("os.fstat", side_effect=temp_stat),
        patch("os.fchown", side_effect=check_group) as set_group,
        patch("os.getgroups", return_value=[group]),
    ):
        if denied:
            with pytest.raises(OSError, match="group assignment denied"):
                snapshot_regular_destinations([path])
        else:
            snapshots = snapshot_regular_destinations([path])
            set_group.reset_mock()
            path.unlink()
            restore_regular_destinations(snapshots)
        set_group.assert_called_once()

    assert _destination_state([path]) == {path: (content, 0o640)}


@pytest.mark.parametrize("filename", ["entity_registry.json", "aaak_entities.md"])
def test_rollback_rejects_silently_lost_setgid(tmp_path, filename):
    quick_setup("personal", [], projects=["Old"], config_dir=tmp_path)
    paths = [tmp_path / name for name in ("entity_registry.json", "aaak_entities.md")]
    paths[1].write_bytes(b"\xff\x80")
    target = tmp_path / filename
    target.chmod(0o2750)
    if not target.stat().st_mode & stat.S_ISGID:
        pytest.skip("filesystem does not retain setgid")
    before = _destination_state(paths)
    real_fchmod = os.fchmod

    def drop_setgid(fd, mode):
        real_fchmod(fd, mode & ~stat.S_ISGID)

    with (
        patch("builtins.input", side_effect=["1", "", "", ""]),
        patch("os.fchmod", drop_setgid),
        pytest.raises(OSError, match="preserve"),
    ):
        run_onboarding(str(tmp_path), config_dir=tmp_path, auto_detect=False)

    assert _destination_state(paths) == before
    assert not list(tmp_path.glob(".*.tmp"))


@pytest.mark.parametrize(
    ("mode", "read_error", "owned", "restored"),
    [
        (0o240, errno.EACCES, True, True),
        (0o204, errno.EACCES, True, True),
        (0o240, errno.EACCES, False, False),
        (0o640, errno.EACCES, True, False),
        (0o240, errno.EPERM, True, False),
    ],
)
def test_rollback_read_denied_on_replacement(tmp_path, mode, read_error, owned, restored):
    from mempalace_code.room_detector_local import restore_regular_destinations

    path = tmp_path / "aaak_entities.md"
    path.write_bytes(b"replacement")
    path.chmod(mode)
    snapshots: dict[Path, tuple[bytes | None, int | None]] = {path: (b"\xff\x00", mode)}
    denied = PermissionError(read_error, "read denied")
    uid = path.stat().st_uid
    with (
        patch("mempalace_code.source_io.read_regular_bytes", side_effect=denied),
        patch("os.geteuid", return_value=uid if owned else uid + 1),
    ):
        if restored:
            restore_regular_destinations(snapshots)
        else:
            with pytest.raises(PermissionError) as failure:
                restore_regular_destinations(snapshots)
            assert failure.value is denied

    assert stat.S_IMODE(path.stat().st_mode) == mode
    path.chmod(0o600)
    assert path.read_bytes() == (b"\xff\x00" if restored else b"replacement")


@pytest.mark.parametrize("note", ["aaak_entities.md", "critical_facts.md"])
@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
@pytest.mark.parametrize("existing", [True, False], ids=["existing", "absent"])
def test_onboarding_rollback_restores_bytes_and_modes(tmp_path, note, after, existing):
    registry = tmp_path / "entity_registry.json"
    codes = tmp_path / "aaak_entities.md"
    facts = tmp_path / "critical_facts.md"
    paths = [registry, codes, facts]
    if existing:
        quick_setup("personal", [], projects=["Old"], config_dir=tmp_path)
        registry.write_bytes(registry.read_text(encoding="utf-8").encode("utf-16"))
        registry.chmod(0o640)
        codes.write_bytes(b"\xff\x80\x00\r\n")
        codes.chmod(0o604)
        facts.write_bytes(bytes(range(256)))
        facts.chmod(0o660)
    before = _destination_state(paths)
    target = tmp_path / note
    published = paths[: paths.index(target) + int(after)]

    for _ in range(2):
        with (
            patch("builtins.input", side_effect=["1", "", "", ""]),
            _fail_publication(paths, target, after=after) as changes,
            pytest.raises(OSError, match="injected publication failure"),
        ):
            run_onboarding(str(tmp_path), config_dir=tmp_path, auto_detect=False)

        assert changes == [*published, *reversed(published)]
        assert _destination_state(paths) == before
        assert not list(tmp_path.glob(".*.tmp"))


@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
@pytest.mark.parametrize("existing", [True, False], ids=["existing", "absent"])
def test_init_rollback_restores_bytes_and_modes(tmp_path, capsys, after, existing):
    from mempalace_code.cli import main

    config = tmp_path / "mempalace.yaml"
    entities = tmp_path / "entities.json"
    paths = [config, entities]
    if existing:
        config.write_bytes(b"wing: old\r\n# \xff\n")
        config.chmod(0o640)
        entities.write_bytes('{"people": ["Old"]}'.encode("utf-16"))
        entities.chmod(0o604)
    (tmp_path / "notes.md").write_text("Alice said she agreed.\n" * 3, encoding="utf-8")
    before = _destination_state(paths)
    published = paths if after else [config]
    argv = ["mempalace-code", "init", str(tmp_path), "--force", "--yes", "--detect-entities"]
    for _ in range(2):
        with (
            patch.object(sys, "argv", [*argv, "--skip-model-download"]),
            _fail_publication(paths, entities, after=after) as changes,
            pytest.raises(SystemExit) as failure,
        ):
            main()

        assert failure.value.code == 1
        assert "injected publication failure" in capsys.readouterr().err
        assert changes == [*published, *reversed(published)]
        assert _destination_state(paths) == before
        assert not list(tmp_path.glob(".*.tmp"))


# ─────────────────────────────────────────────────────────────────────────────
# AC-7: Mode selection bounded retries (unit)
# ─────────────────────────────────────────────────────────────────────────────


def test_ask_mode_bounded_retries():
    """_ask_mode raises _AbortOnboarding after _MAX_RETRIES invalid choices."""
    inputs = iter(["9", "x", "bad"])
    with patch("mempalace_code.onboarding.input", side_effect=lambda _: next(inputs)):
        with pytest.raises(_AbortOnboarding):
            _ask_mode()


def test_ask_mode_valid_on_third_try():
    """Mode selection succeeds if a valid choice arrives within the retry budget."""
    inputs = iter(["bad", "bad", "2"])  # two invalid, then valid
    with patch("mempalace_code.onboarding.input", side_effect=lambda _: next(inputs)):
        mode = _ask_mode()
    assert mode == "personal"


def test_ask_mode_eof_raises_abort():
    with patch("mempalace_code.onboarding.input", side_effect=EOFError):
        with pytest.raises(_AbortOnboarding):
            _ask_mode()


# ─────────────────────────────────────────────────────────────────────────────
# AC-8: Completed minimal explicit flow exits 0 and writes registry/AAAK files
# ─────────────────────────────────────────────────────────────────────────────


def test_malformed_mode_then_minimal_flow_prints_clean_summary(tmp_path):
    """Malformed mode is retried before a zero-person work-mode flow completes."""
    project_dir = tmp_path / "proj"
    project_dir.mkdir()

    # "bad"=retry, "1"=work, then empty people/projects and default wings/scan answers.
    stdin = "bad\n1\n\n\n\n\n"
    result = _run_onboarding_subprocess(stdin, home=tmp_path, project_dir=project_dir)

    _no_traceback(result)
    assert result.returncode == 0, (
        f"expected exit 0 on completion, got {result.returncode}\n"
        f"stdout={result.stdout!r}\nstderr={result.stderr!r}"
    )
    assert "Please enter 1, 2, or 3." in result.stdout
    assert "Setup Complete" in result.stdout
    assert "People: 0" in result.stdout
    assert "People: 0 (" not in result.stdout

    mempalace = tmp_path / ".mempalace"
    assert (mempalace / "entity_registry.json").exists(), "entity_registry.json not written"
    assert (mempalace / "aaak_entities.md").exists(), "aaak_entities.md not written"
    assert (mempalace / "critical_facts.md").exists(), "critical_facts.md not written"
