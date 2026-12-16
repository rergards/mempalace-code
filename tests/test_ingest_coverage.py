"""Compare independently specified source inventories at discovery, storage and read."""

import json
import os
import subprocess

import pytest

from mempalace_code.mining.orchestrator import mine
from mempalace_code.mining.projects import InvalidProjectConfigError, resolve_wing_for_project
from mempalace_code.mining.scanner import scan_project
from mempalace_code.reader import read_slice
from mempalace_code.storage import open_store

DEPLOY = "deploy/app/widget.json"
ENTRY = "docs/plans/2026-01-02/site/catalog/entries/widget"
CONTROL = "docs/control.yaml"
SOURCES = {
    CONTROL: "enabled: true",
    DEPLOY: '{"version":1}',
    ENTRY + ".json": "{}",
    ENTRY + ".md": "# Widget",
}


def _write(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode())


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "checkout"
    _write(root, {"mempalace.yaml": "wing: Sample App", **SOURCES})
    return root


def _scan(root):
    return {p.relative_to(root).as_posix() for p in scan_project(str(root))}


def _mine(root, **kwargs):
    palace = str(root.parent / "palace")
    result = mine(str(root), palace, skip_optimize=True, **kwargs)
    return open_store(palace, create=False, read_only=True), result


def _inventory(store, root, expected):
    assert store.get_source_files("sample_app") == {str(root / name) for name in expected}


def _read(store, path):
    return read_slice(store, str(path), 1, 1, wing="sample_app")


@pytest.mark.parametrize(
    ("setting", "pattern", "excluded"),
    [
        ("scan_skip_dirs", "entries", {ENTRY + ".json", ENTRY + ".md"}),
        ("scan_skip_files", "widget.json", {DEPLOY, ENTRY + ".json"}),
        ("scan_skip_globs", "deploy/app/*.json", {DEPLOY}),
    ],
)
def test_app_exclusion(project, setting, pattern, excluded):
    assert _scan(project) == set(SOURCES)
    _write(project.parent, {".mempalace/config.json": json.dumps({setting: [pattern]})})
    assert _scan(project) == SOURCES.keys() - excluded
    store, _ = _mine(project)
    _inventory(store, project, SOURCES.keys() - excluded)


@pytest.mark.parametrize(
    "path",
    [
        "deploy/build/app.json",
        "deploy/app/package-lock.json",
        "docs/entities.json",
        "docs/unknown.xyz",
    ],
)
def test_builtin_or_unsupported(project, path):
    _write(project, {path: "{}"})
    assert _scan(project) == set(SOURCES)


def test_nested_ignore(project, monkeypatch):
    caller = project.parent / "caller"
    _write(caller, {ENTRY + ".json": "[]"})
    monkeypatch.setenv("GIT_DIR", str(caller / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(caller))
    monkeypatch.setenv("GIT_INDEX_FILE", str(caller / "index"))
    git_env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    subprocess.run(["git", "init", "-q"], cwd=project, env=git_env, check=True)
    subprocess.run(["git", "add", "--", ENTRY + ".json"], cwd=project, env=git_env, check=True)
    assert not (caller / "index").exists()
    assert not (caller / ".git").exists()
    assert (project / ".git/index").is_file()
    _write(project, {"docs/.gitignore": "plans/**/entries/*.json"})
    assert _scan(project) == SOURCES.keys() - {ENTRY + ".json"}
    assert set(scan_project(str(project), respect_gitignore=False)) == {
        project / p for p in SOURCES
    }


def test_project_binding(project):
    assert resolve_wing_for_project(str(project)) == "sample_app"
    store, _ = _mine(project, wing_override="Override")
    assert store.get_source_files("override") == {str(project / p) for p in SOURCES}
    assert _read(store, DEPLOY)["error"] == "unknown_wing"
    _write(project, {"mempalace.yaml": "wing: [invalid]"})
    with pytest.raises(InvalidProjectConfigError):
        _mine(project)


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"\0binary", "binary"),
        (b"  ", "empty"),
        ('"' + "x" * 3999 + '"', "minified"),
        (b" " * 5001, "too_large"),
    ],
)
def test_content_gate(project, data, reason):
    _write(project, {DEPLOY: data, "mempalace.yaml": "wing: Sample App\nmax_file_bytes: 5000"})
    assert _scan(project) == set(SOURCES)
    store, result = _mine(project)
    assert result["files_skipped_by_reason"] == {reason: 1}
    _inventory(store, project, SOURCES.keys() - {DEPLOY})
    assert _read(store, DEPLOY)["error"] == "not_found"
    if reason == "minified":
        store, _ = _mine(project, include_ignored=[DEPLOY])
        _inventory(store, project, SOURCES)


def test_decoding(project):
    _write(
        project,
        {
            DEPLOY: ('"' + "x" * 3998 + '"').encode("utf-16"),
            ENTRY + ".json": b'{"title":"bad byte \xff"}',
        },
    )
    store, result = _mine(project)
    _inventory(store, project, SOURCES)
    assert result["files_lossy_decoded"] == 1
    assert len(_read(store, DEPLOY)["lines"][0]["text"]) == 4000
    assert "�" in _read(store, ENTRY + ".json")["lines"][0]["text"]


def test_read_resolution(project, monkeypatch):
    monkeypatch.chdir(project.parent)
    alias = project / "alias.json"
    alias.symlink_to(project / DEPLOY)
    assert _scan(project) == set(SOURCES)
    store, _ = _mine(project)
    _inventory(store, project, SOURCES)
    for name in [DEPLOY, "app/widget.json", "deploy/tmp/../app/widget.json", alias]:
        assert _read(store, name)["source_file"] == str(project / DEPLOY)
    assert _read(store, "widget.md")["source_file"] == str(project / (ENTRY + ".md"))
    assert _read(store, "widget.json")["error"] == "ambiguous_source"
    assert _read(store, "wrong/widget.json")["error"] == "not_found"


def test_parent_of_symlink_resolves_before_dotdot(project):
    _write(project, {"widget.json": '"different source"'})
    child = project / "deploy/app/child"
    child.mkdir()
    link = project / "link"
    link.symlink_to(child, target_is_directory=True)
    store, _ = _mine(project)
    _inventory(store, project, {*SOURCES, "widget.json"})
    assert _read(store, link / "../widget.json")["source_file"] == str(project / DEPLOY)


def test_symlink_parent_skips_stale_drawers_even_when_both_paths_now_alias(project):
    lexical = project / "app/widget.json"
    _write(project, {"app/widget.json": '"old source"'})
    store, _ = _mine(project)
    lexical.parent.rename(project / "old")
    lexical.parent.symlink_to(project / "deploy/app", target_is_directory=True)
    child = project / "deploy/child"
    child.mkdir()
    (project / "link").symlink_to(child, target_is_directory=True)
    query = project / "link/../app/widget.json"
    assert query.resolve() == lexical.resolve() == project / DEPLOY
    assert _read(store, lexical)["lines"][0]["text"] == '"old source"'
    result = _read(store, query)
    assert result["source_file"] == str(project / DEPLOY)
    assert result["lines"][0]["text"] == SOURCES[DEPLOY]


def test_absent_symlink_target_cannot_select_lexical_neighbor(project, monkeypatch):
    monkeypatch.chdir(project)
    (project / DEPLOY).unlink()
    _write(project, {"widget.json": '"different source"'})
    child = project / "deploy/app/child"
    child.mkdir()
    (project / "link").symlink_to(child, target_is_directory=True)
    store, _ = _mine(project)
    assert _read(store, "link/../widget.json")["error"] == "not_found"


def test_partial_mine_and_retry(project, monkeypatch):
    from mempalace_code.mining import orchestrator

    original = orchestrator._read_source

    def interrupted(path, **kwargs):
        if path == project / DEPLOY:
            raise OSError("synthetic read failure")
        return original(path, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(orchestrator, "_read_source", interrupted)
        store, result = _mine(project)
    assert result["files_failed"] == 1
    _inventory(store, project, SOURCES.keys() - {DEPLOY})
    store, _ = _mine(project)
    _inventory(store, project, SOURCES)
    for name, text in SOURCES.items():
        assert _read(store, name)["lines"][0]["text"] == text


def test_read_miss_cannot_explain_source_history(project):
    store, _ = _mine(project)
    source = project / "sub/new.py"
    missing = _read(store, source)
    assert missing["error"] == "not_found"
    hint = missing["hint"]
    assert "requested wing" in hint
    assert "clue" in hint
    assert "may be stale" in hint
    assert "unknown" in hint
    assert "exact Source path" in hint
    assert "mine summary" in hint

    _write(project, {"sub/new.py": "new = 1"})
    assert _read(store, source) == missing
    os.utime(source, (1, 1))
    _write(project, {"first.md": "unrelated update"})
    store, _ = _mine(project, limit=1)
    assert _read(store, "first.md")["lines"][0]["text"] == "unrelated update"
    assert _read(store, source) == missing

    _write(project, {".gitignore": "sub/new.py"})
    store, _ = _mine(project)
    assert _read(store, source) == missing
    _write(project, {".gitignore": ""})
    store, _ = _mine(project)
    assert _read(store, source)["lines"][0]["text"] == "new = 1"
    source.unlink()
    store, _ = _mine(project)
    assert _read(store, source) == missing
    project.rename(project.parent / "offline")
    assert _read(store, source) == missing


def test_stale_limited_and_same_size_edit(project):
    store, _ = _mine(project)
    _inventory(store, project, SOURCES)
    path = project / DEPLOY
    stat = path.stat()
    _write(project, {DEPLOY: '{"version":2}'})
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    assert _read(store, DEPLOY)["lines"][0]["text"] == SOURCES[DEPLOY]
    store, _ = _mine(project)
    assert _read(store, DEPLOY)["lines"][0]["text"] == '{"version":2}'
    path.unlink()
    _write(project, {"first.md": "first"})
    store, result = _mine(project, limit=1)
    assert result["stale_drawers_removed"] == 0
    _inventory(store, project, {*SOURCES, "first.md"})
    store, _ = _mine(project)
    _inventory(store, project, (SOURCES.keys() - {DEPLOY}) | {"first.md"})


def test_long_markdown_line_and_multiline_json(project):
    long_line = "words " * 1500 + "end"
    data = '[\n"' + "x" * 4001 + '",\n1,\n2,\n3\n]'
    _write(project, {ENTRY + ".md": long_line, DEPLOY: data})
    store, _ = _mine(project)
    _inventory(store, project, SOURCES)
    assert _read(store, ENTRY + ".md")["lines"][0]["text"] == long_line
    assert _read(store, DEPLOY)["lines"][0]["text"] == "["


def test_new_limited_mine_leaves_deeper_paths_unvisited(project):
    _write(project, {"first.md": "first"})
    store, _ = _mine(project, limit=1)
    _inventory(store, project, {"first.md"})
    assert _read(store, DEPLOY)["error"] == "not_found"
    store, _ = _mine(project)
    _inventory(store, project, {*SOURCES, "first.md"})


def test_new_exclusion_preserves_manual_and_other_project(project):
    _mine(project)
    other = project.parent / "other"
    _write(other, {"mempalace.yaml": "wing: Sample App", DEPLOY: "{}"})
    _mine(other)
    palace = str(project.parent / "palace")
    writer = open_store(palace, create=False)
    writer.add(
        ids=["manual"],
        documents=["independent note"],
        metadatas=[{"wing": "sample_app", "room": "general", "source_file": str(project / DEPLOY)}],
    )
    _write(project, {".gitignore": DEPLOY})
    store, result = _mine(project)
    assert result["stale_drawers_removed"] == 1
    assert store.get(where={"source_file": str(project / DEPLOY)})["ids"] == ["manual"]
    assert _read(store, other / DEPLOY)["lines"][0]["text"] == "{}"
