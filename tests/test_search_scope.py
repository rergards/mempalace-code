"""Project scoping uses mining names and filters before vector ranking."""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from mempalace_code import search_owner
from mempalace_code.mining.projects import (
    INIT_MARKERS,
    PROJECT_MARKER_GLOBS,
    PROJECT_MARKERS,
    classify_project_root,
    derive_wing_name,
    resolve_wing_for_project,
)
from mempalace_code.search_scope import (
    IDENTITY_BYTES,
    ScopeError,
    SearchScope,
    add_scope_arguments,
    encode_identity,
    identity_wing,
    local_identity,
)
from mempalace_code.searcher import _search_memories_in_store, search_memories


@pytest.mark.parametrize(
    ("origin", "config", "expected"),
    [
        ("https://example.test/group/Repo-Name.git", "", "repo_name"),
        ("git@example.test:group/Repo-Name.git", "", "repo_name"),
        ("mirror:/work/Repo-Name", "", "repo_name"),
        ("", "", "task_copy"),
        ("https://example.test/wrong.git", "wing: declared_wing", "declared_wing"),
        ("", "wing: hyphen-wing", "hyphen-wing"),
        ("", "wing: 12345", "12345"),
        ("", "wing: My-Solution\ndotnet_structure: true", "my_solution"),
    ],
)
def test_identity_uses_mining_names(tmp_path, origin, config, expected):
    root = tmp_path / "task-copy"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    if origin:
        subprocess.run(["git", "-C", str(root), "remote", "add", "origin", origin], check=True)
    if config:
        (root / "mempalace.yaml").write_text(config)
        mined = resolve_wing_for_project(str(root))
    else:
        mined = derive_wing_name(str(root))
    data = yaml.safe_load(config) or {}
    wing = str(data["wing"]) if "wing" in data else ""
    kind = "dotnet" if data.get("dotnet_structure") else "plain"
    assert identity_wing(encode_identity(root.name, origin, wing, kind)) == mined == expected


@pytest.mark.parametrize(
    "identity",
    [
        None,
        "",
        "mempalace-project-v2:::3939:plain",
        "mempalace-project-v1:61::",
        "mempalace-project-v2:ff:::plain",
        "x" * (IDENTITY_BYTES + 1),
        encode_identity("x", kind="unknown"),
        encode_identity("x", kind="resolved"),
        encode_identity("x", kind="dotnet"),
        encode_identity("../other"),
        encode_identity("x", wing="a" * 257),
        encode_identity("x", origin="a" * 4097),
        encode_identity("a" * 257),
        encode_identity("x", wing="nul\x00"),
    ],
)
def test_invalid_project_facts_fail_closed(identity):
    with pytest.raises(ScopeError, match="^project_unresolved$"):
        identity_wing(identity)


def test_local_root_discovery(tmp_path):
    root = tmp_path / "repo"
    nested = root / "src" / "nested"
    nested.mkdir(parents=True)
    (root / ".git").write_text("gitdir: irrelevant-for-explicit-wing")
    (root / "mempalace.yaml").write_text("wing: hyphen-wing")
    assert identity_wing(local_identity(nested)) == "hyphen-wing"
    subproject = root / "src"
    (subproject / "mempal.yaml").write_text("wing: child")
    assert identity_wing(local_identity(nested)) == "child"
    (subproject / "mempal.yaml").write_text("wing: [invalid]")
    assert local_identity(nested) == ""
    assert local_identity(tmp_path) == ""


def test_local_dotnet_implicit_wing(tmp_path):
    (tmp_path / "mempalace.yaml").write_text("dotnet_structure: true")
    (tmp_path / "Root-Solution.sln").write_text("")
    assert identity_wing(local_identity(tmp_path)) == resolve_wing_for_project(str(tmp_path))


def test_local_git_origin_from_subdirectory_without_yaml(tmp_path):
    root = tmp_path / "task-copy"
    subdir = root / "src"
    subdir.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(
        ["git", "-C", str(root), "remote", "add", "origin", "mirror:/work/actual-project"],
        check=True,
    )
    assert identity_wing(local_identity(subdir)) == derive_wing_name(str(root)) == "actual_project"


def test_broken_worktree_pointer_is_unresolved(tmp_path):
    (tmp_path / ".git").write_text("gitdir: missing\n")
    assert local_identity(tmp_path) == ""


def write_policy(path, **kwargs):
    path.write_text(json.dumps({"version": 1, **kwargs}))
    return SearchScope(path)


def test_groups_are_symmetric_direct_and_ceiling_intersects(tmp_path):
    path = tmp_path / "scope.json"
    scope = write_policy(path, related_wing_groups=[["a", "b"], ["b", "c"]])

    def allowed(own):
        return scope.allowed_wings(encode_identity(own))

    assert allowed("a") == {"a", "b"}
    assert allowed("b") == {"a", "b", "c"}
    assert allowed("c") == {"b", "c"}
    assert allowed("absent") == {"absent"}
    write_policy(path, related_wing_groups=[["a", "b"]], allowed_wings=["b"])
    assert allowed("a") == {"b"}
    assert allowed("c") == set()
    write_policy(path, allowed_wings=[])
    assert allowed("a") == set()


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        {"version": 2},
        {"version": True},
        {"version": 1, "related_wing_groups": "all"},
        {"version": 1, "related_wing_groups": [["a"], [None]]},
        {"version": 1, "allowed_wings": "a"},
        {"version": 1, "allowed_wings": [""]},
        {"version": 1, "unknown": []},
    ],
)
def test_invalid_server_policy_refuses_entire_request(tmp_path, data):
    path = tmp_path / "scope.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ScopeError, match="^scope_unavailable$"):
        SearchScope(path).allowed_wings(encode_identity("a"))
    path.unlink()
    with pytest.raises(ScopeError, match="^scope_unavailable$"):
        SearchScope(path).allowed_wings(encode_identity("a"))


def test_filter_is_before_top_k_and_errors_do_not_leak(tmp_path, pin_cosine):
    from mempalace_code.storage import open_store

    store = open_store(str(tmp_path / "palace"))
    query = pin_cosine("ranking proof", 1, 4)
    docs = [
        pin_cosine("secret forbidden", 1, 1),
        pin_cosine("own evidence", 0.7, 2),
        pin_cosine("related evidence", 0.8, 3),
    ]
    store.add(
        ids=["secret", "own", "related"],
        documents=docs,
        metadatas=[{"wing": wing, "room": "general"} for wing in ("forbidden", "a", "b")],
    )
    scope = frozenset({"a", "b"})
    result = search_memories(query, str(tmp_path / "palace"), n_results=2, allowed_wings=scope)
    assert [hit["id"] for hit in result["results"]] == ["related", "own"]
    result = _search_memories_in_store(store, query, None, None, 1, allowed_wings=scope)
    assert [hit["id"] for hit in result["results"]] == ["related"]
    for wing in ("forbidden", "unseen"):
        result = search_memories(query, str(tmp_path / "palace"), wing=wing, allowed_wings=scope)
        assert result == {"error": "scope_denied", "error_code": "scope_denied", "retryable": False}
    for wing, room, allowed in [
        (None, None, frozenset()),
        (None, "secret-room", scope),
        (None, None, frozenset({"absent"})),
    ]:
        result = _search_memories_in_store(store, query, wing, room, 2, allowed_wings=allowed)
        assert result["results"] == []


def test_owner_resolves_each_request_even_if_attachment_does_not(tmp_path):
    calls = []

    def search(**kwargs):
        calls.append(kwargs)
        return {"results": []}

    path = tmp_path / "scope.json"
    policy = write_policy(path, related_wing_groups=[["a", "b"]])
    owner = search_owner.SearchOwner(search, scope=policy)
    request = {"id": "one", "arguments": {"query": "x"}}
    assert json.loads(owner.execute(request))["result"]["error_code"] == "project_unresolved"
    assert calls == []
    request["project_identity"] = encode_identity("a")
    owner.execute(request)
    assert calls[-1]["allowed_wings"] == {"a", "b"}
    write_policy(path, allowed_wings=["a"])
    owner.execute(request)
    assert calls[-1]["allowed_wings"] == {"a"}
    request["project_identity"] = encode_identity("b")
    owner.execute(request)
    assert calls[-1]["allowed_wings"] == set()
    path.write_text("bad JSON")
    assert json.loads(owner.execute(request))["result"]["error_code"] == "scope_unavailable"
    assert len(calls) == 3


def test_project_identity_cannot_supply_policy_or_allowed_wings():
    request = {
        "id": "one",
        "deadline": __import__("time").monotonic() + 20,
        "tool": "mempalace_search",
        "arguments": {"query": "x"},
        "project_identity": encode_identity("a"),
    }
    search_owner.validate_request(request)
    request["allowed_wings"] = ["forbidden"]
    with pytest.raises(ValueError, match="Invalid request fields"):
        search_owner.validate_request(request)


def test_policy_path_is_absolute_in_both_server_parsers(tmp_path):
    parser = argparse.ArgumentParser()
    add_scope_arguments(parser)
    with pytest.raises(SystemExit, match="2"):
        parser.parse_args(["--search-scope-config", "scope.json"])
    assert parser.parse_args(
        ["--search-scope-config", str(tmp_path / "scope.json")]
    ).search_scope_config.is_absolute()


@pytest.mark.parametrize("control", ["\u007f", "\u0085", "\u0001"])
def test_policy_rejects_unicode_controls_even_in_unrelated_group(tmp_path, control):
    scope = write_policy(tmp_path / "scope.json", related_wing_groups=[["a"], ["b" + control]])
    with pytest.raises(ScopeError, match="scope_unavailable"):
        scope.allowed_wings(encode_identity("a"))


def test_nonregular_policy_refuses_and_recovers(tmp_path):
    path = tmp_path / "scope.json"
    os.mkfifo(path)
    scope = SearchScope(path)
    with pytest.raises(ScopeError, match="scope_unavailable"):
        scope.allowed_wings(encode_identity("a"))
    path.unlink()
    write_policy(path, related_wing_groups=[["a", "b"]])
    assert scope.allowed_wings(encode_identity("a")) == {"a", "b"}
    path.unlink()
    path.symlink_to(tmp_path / "not-present")
    with pytest.raises(ScopeError, match="scope_unavailable"):
        scope.allowed_wings(encode_identity("a"))


def documented_collector():
    doc = (Path(__file__).resolve().parents[1] / "docs/operations/PROJECT_SEARCH.md").read_text()
    return "hex() {" + doc.split("hex() {", 1)[1].split("# In a local test", 1)[0]


@pytest.fixture(autouse=True)
def collector_awk(tmp_path, monkeypatch):
    command = shlex.split(os.environ.get("MEMPALACE_TEST_COLLECTOR_AWK", "awk"))
    binary = shutil.which(command[0])
    assert binary, f"Requested awk unavailable: {command}"
    shim = tmp_path / "awk-bin"
    shim.mkdir()
    executable = shim / "awk"
    executable.write_text("#!/bin/sh\nexec " + shlex.join([binary, *command[1:]]) + ' "$@"\n')
    executable.chmod(0o700)
    monkeypatch.setenv("PATH", str(shim) + os.pathsep + os.environ["PATH"])


def test_collector_real_style_rooms_matches_mining(tmp_path):
    (tmp_path / "mempalace.yaml").write_text(
        "wing: fixture_app\nrooms:\n  - name: source\n"
        "    description: Synthetic source room\n    keywords: [code, fixture]\n"
        "  - name: docs\n    description: |\n      wing: ignored\n"
        "    keywords:\n      - documentation\n# TAB allowed here\t\n"
    )
    result = collect_documented_identity(tmp_path)
    assert result.returncode == 0, result.stderr
    assert identity_wing(result.stdout) == resolve_wing_for_project(str(tmp_path)) == "fixture_app"


@pytest.mark.parametrize("dotnet", [False, True])
def test_collector_column_zero_rooms_matches_mining(tmp_path, dotnet):
    config = (
        "wing: fixture_app\nrooms:\n- name: branding\n"
        "  description: Files from branding/\n  keywords: []\n"
        "- name: general\n  description: Files that don't fit other rooms\n"
        "  keywords: []\n"
    )
    if dotnet:
        config += "dotnet_structure: true\n"
        (tmp_path / "Fixture.sln").write_text("")
    (tmp_path / "mempalace.yaml").write_text(config)
    result = collect_documented_identity(tmp_path)
    assert result.returncode == 0, result.stderr
    assert identity_wing(result.stdout) == resolve_wing_for_project(str(tmp_path)) == "fixture_app"
    assert result.stdout.rsplit(":", 1)[1] == ("dotnet" if dotnet else "plain")


COLUMN_ZERO_ACCEPT_CASES = {
    "empty-key-ending-colon": "room::\n- name: branding\n",
    "question-plain-apostrophe": "description: ?'tis\nrooms:\n- ?'tis\n",
    "empty-key-with-colon": "room:types:\n- name: branding\n",
    "sequence-items": "rooms:\n- name: branding\n  keywords: []\n- name: general\n",
    "bare-item": "rooms:  # fixture\n-\n  name: general\n- name: branding\n",
    "plain-apostrophe": "description: Files that don't fit other rooms\n",
    "plain-double-quote": 'description: Files with a " character\n',
    "plain-key-quotes": "artists': one\nartists\": two\n",
    "plain-key-colon-quotes": "artists:genre': one\n",
    "sequence-plain-quotes": "rooms:\n- don't stop\n- a \" character\n",
}


@pytest.mark.parametrize("config", COLUMN_ZERO_ACCEPT_CASES.values(), ids=COLUMN_ZERO_ACCEPT_CASES)
def test_collector_plain_quotes_and_column_zero_sequences_match_mining(tmp_path, config):
    (tmp_path / "mempalace.yaml").write_text("wing: fixture_app\n" + config)
    result = collect_documented_identity(tmp_path)
    assert result.returncode == 0, result.stderr
    assert identity_wing(result.stdout) == resolve_wing_for_project(str(tmp_path)) == "fixture_app"


@pytest.mark.parametrize("suffix", ["\u00a0", "\t", "\r", "\x7f"])
def test_collector_refuses_nonprintable_ascii_origin(tmp_path, suffix):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "remote", "add", "origin", "mirror:/fixture/app.git" + suffix],
        check=True,
    )
    result = collect_documented_identity(tmp_path)
    assert result.returncode != 0
    assert result.stdout == ""


def collect_documented_identity(root):
    return subprocess.run(
        ["sh", "-c", documented_collector() + '\nprintf %s "$project_identity"'],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=10,
    )


def test_collector_ignores_indented_wing_in_room_description(tmp_path):
    (tmp_path / "mempalace.yaml").write_text(
        "rooms:\n  - name: docs\n    description: |\n      wing: website\n"
    )
    assert resolve_wing_for_project(str(tmp_path)) != "website"
    result = collect_documented_identity(tmp_path)
    assert result.returncode == 0, result.stderr
    assert identity_wing(result.stdout) == resolve_wing_for_project(str(tmp_path))


@pytest.mark.parametrize("origin", ["", "mirror:/fixture/app.git"])
def test_collector_without_declared_wing_uses_mining_fallback(tmp_path, origin):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    if origin:
        subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", origin], check=True)
    (tmp_path / "mempalace.yaml").write_text("rooms: []\n")
    result = collect_documented_identity(tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout.split(":")[-2:] == ["", "plain"]
    assert identity_wing(result.stdout) == resolve_wing_for_project(str(tmp_path))


@pytest.mark.parametrize(
    "config",
    [
        "wing: hyphen-wing\nrooms: []\n",
        "wing: My-Solution\ndotnet_structure: true\n",
        "wing: 12345\n",
        "# no wing\nrooms: []\n",
    ],
)
def test_collector_scalar_facts_match_mining(tmp_path, config):
    (tmp_path / "mempalace.yaml").write_text(config)
    result = collect_documented_identity(tmp_path)
    assert result.returncode == 0, result.stderr
    assert identity_wing(result.stdout) == resolve_wing_for_project(str(tmp_path))


@pytest.mark.parametrize(
    "config",
    [
        b"wing: \talpha\n",
        b"wing: alpha\t\n",
        b"dotnet_structure: \ttrue\nwing: alpha\n",
        b"wing: alpha\r\n",
        b"# comment\r\nwing: alpha\n",
        b"\v\nwing: alpha\n",
        b"\f\nwing: alpha\n",
        b"# comment\x00\nwing: alpha\n",
        b"wing: alpha\n# comment\x00\n",
        b"# comment\x01\nwing: alpha\n",
        b"# comment\xff\nwing: alpha\n",
    ],
)
def test_collector_refuses_yaml_control_bytes(tmp_path, config):
    (tmp_path / "mempalace.yaml").write_bytes(config)
    try:
        mined = resolve_wing_for_project(str(tmp_path))
    except ValueError:
        mined = None
    result = collect_documented_identity(tmp_path)
    assert result.returncode != 0, (mined, result.stdout)
    assert result.stdout == ""


@pytest.mark.parametrize(
    "config",
    [
        "wing:   alpha   \nrooms:  []  \n",
        "wing: My-Solution  \ndotnet_structure:  true   \n",
        "   # printable comment\n   \nwing: 0\n",
        "wing: _alpha_123\ndotnet_structure: false\n",
        '--- # document\nwing: alpha\nignored: "closed \\" quote"\n',
        "wing: alpha\nignored: 'closed '' quote'\n",
        "wing: alpha\nignored: {key: value}\n# unmatched quotes \"' and brackets [{\n",
    ],
)
def test_collector_ascii_yaml_spacing_matches_mining(tmp_path, config):
    (tmp_path / "mempalace.yaml").write_text(config)
    result = collect_documented_identity(tmp_path)
    assert result.returncode == 0, result.stderr
    assert identity_wing(result.stdout) == resolve_wing_for_project(str(tmp_path))


def test_collector_markers_equal_mining_markers():
    loops = re.findall(r"for (?:marker|pattern) in (.*?); do", documented_collector(), re.S)
    markers = {token for loop in loops for token in shlex.split(loop.replace("\\\n", ""))}
    assert markers == PROJECT_MARKERS | INIT_MARKERS | set(PROJECT_MARKER_GLOBS)


@pytest.mark.parametrize(
    "marker", ["Billing.csproj", "Billing.sln", ".Billing.csproj", "..sln", ".sln", ".csproj"]
)
@pytest.mark.parametrize("config", ["", "wing: Billing-App\ndotnet_structure: true\n"])
def test_collector_nearest_dotnet_marker_matches_mining(tmp_path, marker, config):
    root = tmp_path / "repo"
    project = root / "billing"
    cwd = project / "src"
    cwd.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (project / marker).write_text("")
    if config:
        (project / "mempalace.yaml").write_text(config)
    nearest = next(
        path for path in (cwd, *cwd.parents) if classify_project_root(path)[0] != "parent"
    )
    assert nearest == project
    mined = resolve_wing_for_project(str(nearest))
    assert mined != resolve_wing_for_project(str(root))
    result = collect_documented_identity(cwd)
    assert result.returncode == 0, result.stderr
    assert bytes.fromhex(result.stdout.split(":")[1]).decode() == project.name
    assert identity_wing(result.stdout) == mined


@pytest.mark.parametrize("marker", ["Billing.csproj", "Billing.sln"])
@pytest.mark.parametrize("kind", ["symlink", "directory", "fifo"])
def test_collector_ignores_nonregular_dotnet_markers(tmp_path, marker, kind):
    root = tmp_path / "repo"
    project = root / "billing"
    project.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    target = project / marker
    if kind == "symlink":
        (tmp_path / "target").write_text("")
        target.symlink_to(tmp_path / "target")
    elif kind == "directory":
        target.mkdir()
    else:
        os.mkfifo(target)
    assert classify_project_root(project)[0] == "parent"
    result = collect_documented_identity(project)
    assert result.returncode == 0, result.stderr
    assert identity_wing(result.stdout) == resolve_wing_for_project(str(root))


def test_collector_refuses_implicit_dotnet_solution_selection(tmp_path):
    (tmp_path / "mempalace.yaml").write_text("dotnet_structure: true\n")
    (tmp_path / "Billing.sln").write_text("")
    assert resolve_wing_for_project(str(tmp_path)) == "billing"
    result = collect_documented_identity(tmp_path)
    assert result.returncode != 0
    assert result.stdout == ""


@pytest.mark.parametrize("name", ["app\n", "app\n\n", "app\npart", "parent\n/app"])
@pytest.mark.parametrize("subdir", ["", "src"])
def test_collector_refuses_newlines_in_project_paths(tmp_path, name, subdir):
    project = tmp_path / name
    sibling = tmp_path / name.replace("\n", "")
    (project / subdir).mkdir(parents=True)
    sibling.mkdir(parents=True)
    (project / "mempalace.yaml").write_text("wing: actual\n")
    (sibling / "mempalace.yaml").write_text("wing: wrong\n")
    assert resolve_wing_for_project(str(project)) == "actual"
    result = collect_documented_identity(project / subdir)
    assert result.returncode != 0, result.stdout
    assert result.stdout == ""


@pytest.mark.parametrize("suffix", ["\n", "\n\n", "\nother"])
def test_collector_refuses_multiline_git_toplevel(tmp_path, monkeypatch, suffix):
    project = tmp_path / "app"
    (project / ".git").mkdir(parents=True)
    executable_dir = tmp_path / "bin"
    executable_dir.mkdir()
    git = executable_dir / "git"
    git.write_text(
        '#!/bin/sh\ncase "$3" in\n'
        'rev-parse) printf "%s\\n" "$FIXTURE_GIT_ROOT" ;;\n'
        'remote) printf "%s\\n" fixture-origin.git ;;\n'
        "*) exit 1 ;;\nesac\n"
    )
    git.chmod(0o700)
    monkeypatch.setenv("PATH", str(executable_dir) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("FIXTURE_GIT_ROOT", str(project) + suffix)
    assert classify_project_root(project)[0] == "project"
    assert resolve_wing_for_project(str(project)) == "fixture_origin"
    result = collect_documented_identity(project)
    assert result.returncode != 0, result.stdout
    assert result.stdout == ""


@pytest.mark.parametrize(
    "origin",
    [
        "https://example.test/group/app.git\n",
        "https://example.test/group/app.git\n\n",
        "\nhttps://example.test/group/app.git",
        "https://example.test/first.git\nhttps://example.test/second.git",
        "https://example.test",
        "ssh://git@example.test",
        "ssh://git@example.test:2222",
        "https://example.test/",
        "https://example.test///",
        "https://example.test/app.git?query",
        "https://example.test/app.git#fragment",
    ],
)
def test_collector_refuses_ambiguous_origin(tmp_path, origin):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", origin], check=True)
    mined = resolve_wing_for_project(str(tmp_path))
    result = collect_documented_identity(tmp_path)
    assert result.returncode != 0, (mined, result.stdout)
    assert result.stdout == ""


@pytest.mark.parametrize(
    "origin",
    [
        "https://example.test/group/Repo-Name.git",
        "ssh://git@example.test:2222/group/Repo-Name.git/",
        "https://example.test//Repo-Name.git///",
        "git@example.test:group/Repo-Name.git",
        "mirror:/fixture/Repo-Name.git",
        " https://example.test/group/Repo-Name.git ",
    ],
)
def test_collector_origin_basename_matches_mining(tmp_path, origin):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", origin], check=True)
    result = collect_documented_identity(tmp_path)
    assert result.returncode == 0, result.stderr
    assert identity_wing(result.stdout) == resolve_wing_for_project(str(tmp_path))
    assert bytes.fromhex(result.stdout.split(":")[2]).decode() == "Repo-Name.git"


@pytest.mark.parametrize(
    "config",
    [
        "wing: app\nwing: other\n",
        "wing: 0123\n",
        "wing: 0xFF\n",
        "wing: off\n",
        "wing: null\n",
        'wing: "quoted"\n',
        "wing: app # comment\n",
        "wing:\n",
        "wing:app\n",
        "dotnet_structure: true\ndotnet_structure: false\nwing: app\n",
        "dotnet_structure: yes\nwing: app\n",
        "dotnet_structure:\ttrue\nwing: app\n",
    ],
)
def test_collector_refuses_malformed_top_level_declarations(tmp_path, config):
    (tmp_path / "mempalace.yaml").write_text(config)
    result = collect_documented_identity(tmp_path)
    assert result.returncode != 0
    assert result.stdout == ""


@pytest.mark.parametrize(
    ("config", "wing"),
    [
        ("rooms:[]\n", ""),
        ("# TAB is ignored\t\nwing: fixture\n", "fixture"),
        ("ignored:\tvalue\nwing: fixture\n", "fixture"),
    ],
)
def test_collector_ignores_other_lines_without_validating_yaml(tmp_path, config, wing):
    (tmp_path / "mempalace.yaml").write_text(config)
    result = collect_documented_identity(tmp_path)
    assert result.returncode == 0, result.stderr
    assert bytes.fromhex(result.stdout.split(":")[3]).decode() == wing


YAML_FORM_CASES = {
    "explicit-value-sequence": "data:\n- ? normal\n  : - 'continued\nwing: other\nend'\n",
    "explicit-value-dotnet": "wing: My-App\ndata:\n- ? normal\n  : - 'continued\ndotnet_structure: true\nend'\n",
    "explicit-sequence-key": "rooms:\n- ? 'continued\nwing: other\nend'\n  : value\n  name: general\n",
    "explicit-indented-key": 'rooms:\n  ? "continued\nwing: other\nend"\n  : value\n',
    "explicit-sequence-dotnet-key": "wing: My-App\nrooms:\n- ? 'continued\ndotnet_structure: true\nend'\n  : value\n  name: general\n",
    "column-zero-after-indented-value": "wing: x\nrooms:\n  sub: x\n- y\n",
    "column-zero-commented-key": "wing: x\nignored # comment:\n- name: docs\n",
    "column-zero-after-wing": "wing: x\n- name: docs\n",
    "column-zero-document-start": "- name: docs\nwing: x\n",
    "column-zero-inline-value": "wing: x\nrooms: []\n- name: docs\n",
    "column-zero-inline-hash": "wing: x\nrooms:#value\n- name: docs\n",
    "column-zero-after-marker": "rooms:\n---\n- name: docs\nwing: x\n",
    "plain-key-colon-multiline": "artists:genre': 'one\nwing: other\nend' # '\n",
    "column-zero-after-other-key": "rooms:\n- name: docs\nother: value\n- name: extra\n",
    "column-zero-double-quote": 'rooms:\n- "continued\nwing: other\nend"\n',
    "column-zero-single-quote": "rooms:\n- 'continued\nwing: other\nend'\n",
    "column-zero-mapping-quote": 'rooms:\n- description: "continued\nwing: other\nend"\n',
    "double-quoted-key": '"wing": alpha\n',
    "plain-continuation": "wing: north\n  campus\n",
    "single-quoted-key": "'wing': alpha\n",
    "escaped-key": '"wi\\u006eg": alpha\n',
    "complex-key": "? wing\n: alpha\n",
    "flow-root": "{wing: alpha}\n",
    "merge-inline": "<<: {wing: alpha}\n",
    "merge-alias": "base: &base {wing: alpha}\n<<: *base\n",
    "anchored-key": "&key wing: alpha\n",
    "tagged-key": "!!str wing: alpha\n",
    "space-before-colon": "wing : alpha\n",
    "tab-before-colon": "wing\t: alpha\n",
    "indented-root": "  wing: alpha\n  rooms: []\n",
    "indented-root-after-marker": "--- # document\n  wing: alpha\n",
    "continuation-after-comment": "wing: north\n\n  # comment\n  campus\n",
    "dotnet-continuation": "wing: My-Solution\ndotnet_structure: true\n  campus\n",
    "double-quoted-value": 'ignored: "continued\nwing: other\nend"\n',
    "single-quoted-value": "ignored: 'continued\nwing: other\nend'\n",
    "flow-list-value": "ignored: [continued,\nwing: other\n]\n",
    "flow-map-value": "ignored: {continued: value,\nwing: other\n}\n",
    "indented-double-quote": 'ignored:\n  value: "continued\nwing: other\nend"\n',
    "indented-single-quote": "ignored:\n  value: 'continued\nwing: other\nend'\n",
    "sequence-double-quote": 'ignored:\n  - "continued\nwing: other\nend"\n',
    "sequence-single-quote": "ignored:\n  - 'continued\nwing: other\nend'\n",
    "sequence-flow-list": "ignored:\n  - [continued,\nwing: other\n]\n",
    "sequence-flow-map": "ignored:\n  - {continued: value,\nwing: other\n}\n",
    "anchored-quote": 'ignored: &value "continued\nwing: other\nend"\n',
    "tagged-quote": "ignored: !!str 'continued\nwing: other\nend'\n",
    "escaped-closing-quote": 'ignored: "continued\\"\nwing: other\nend"\n',
    "doubled-single-quote": "ignored: 'continued''\nwing: other\nend'\n",
    "flow-comment-close": "ignored: [value # ]\nwing: other\n]\n",
    "unclosed-flow": "ignored: [invalid YAML\nwing: fixture\n",
    "quoted-flow-item": 'ignored: ["closed"]\nwing: fixture\n',
    "nested-flow-list": "ignored: [[nested]]\nwing: fixture\n",
    "nested-flow-map": "ignored: {key: {other: value}}\nwing: fixture\n",
    "apostrophe-in-plain-key": "artists': 'one\nwing: other\nend' # '\n",
    "double-quote-in-plain-key": 'artists": "one\nwing: other\nend" # "\n',
}
# The same key spellings can silently change .NET normalization, even with a declared wing.
YAML_FORM_CASES.update(
    {
        "dotnet-" + name: "wing: My-Solution\n"
        + YAML_FORM_CASES[name]
        .replace("wing", "dotnet_structure")
        .replace("wi\\u006eg", "dotnet_\\u0073tructure")
        .replace("alpha", "true")
        for name in (
            "double-quoted-key",
            "single-quoted-key",
            "escaped-key",
            "complex-key",
            "flow-root",
            "merge-inline",
            "merge-alias",
            "anchored-key",
            "tagged-key",
            "space-before-colon",
            "tab-before-colon",
            "indented-root",
            "indented-root-after-marker",
        )
    }
)


@pytest.mark.parametrize("config", YAML_FORM_CASES.values(), ids=YAML_FORM_CASES.keys())
def test_collector_refuses_ambiguous_yaml_forms(tmp_path, config):
    (tmp_path / "mempalace.yaml").write_text(config)
    result = collect_documented_identity(tmp_path)
    if result.returncode == 0:
        assert identity_wing(result.stdout) == resolve_wing_for_project(str(tmp_path)), config
    assert result.returncode != 0, config
    assert result.stdout == ""


def test_collector_differential_yaml_corpus(tmp_path):
    prefixes = ["", "# fixture\n\n", "---\n", "--- # document\n# fixture\n"]
    fragments = [
        "rooms: []\n",
        "rooms:\n  - name: docs\n    description: Synthetic room\n    keywords: []\n",
        "rooms:\n  - name: docs\n    description: |\n      wing: ignored\n",
        'ignored: "closed"\n',
        "ignored: 'closed'\n",
        "ignored: [code, fixture]\n",
        "ignored: {key: value}\n",
        "dotnet_structure: true\n",
        "dotnet_structure: false\n",
        '# unmatched quote " and bracket [ in a comment\n\n',
        *COLUMN_ZERO_ACCEPT_CASES.values(),
        *YAML_FORM_CASES.values(),
    ]
    config_path = tmp_path / "mempalace.yaml"
    # Fixed Cartesian product, with each fragment on both sides of the declaration.
    for prefix in prefixes:
        for fragment in fragments:
            for config in (
                prefix + fragment + "wing: fixture\n",
                prefix + "wing: fixture\n" + fragment,
            ):
                config_path.write_text(config)
                result = collect_documented_identity(tmp_path)
                if result.returncode != 0:
                    assert result.stdout == "", config
                    continue
                collected = identity_wing(result.stdout)
                try:
                    mined = resolve_wing_for_project(str(tmp_path))
                except ValueError:
                    # Invalid YAML may still declare simple client facts; no validity claim.
                    declarations = re.findall(r"^wing: +([A-Za-z_][A-Za-z0-9_-]*) *$", config, re.M)
                    assert declarations == ["fixture"], config
                    assert collected == "fixture", config
                else:
                    assert collected == mined, config
                    data = yaml.safe_load(config)
                    assert result.stdout.rsplit(":", 1)[1] == (
                        "dotnet" if data.get("dotnet_structure") else "plain"
                    ), config


def test_local_selected_wing_reaches_policy_and_storage_verbatim(tmp_path, pin_cosine):
    from mempalace_code.storage import open_store

    project = tmp_path / "project"
    project.mkdir()
    (project / "mempalace.yaml").write_text('wing: "e.\u0301"\n')
    mined = resolve_wing_for_project(str(project))
    assert mined == "e\u0301"
    identity = local_identity(project)
    assert identity_wing(identity) == mined
    scope = write_policy(tmp_path / "policy.json", allowed_wings=[mined])
    allowed = scope.allowed_wings(identity)
    assert allowed == {mined}
    store = open_store(str(tmp_path / "palace"))
    query = pin_cosine("unicode comparison", 1, 6)
    store.add(
        ids=["own", "other"],
        documents=[pin_cosine("own", 0.8, 7), pin_cosine("other", 1, 8)],
        metadatas=[{"wing": wing, "room": "general"} for wing in (mined, "é")],
    )
    result = _search_memories_in_store(store, query, None, None, 2, allowed_wings=allowed)
    assert [hit["id"] for hit in result["results"]] == ["own"]


def test_owner_never_parses_client_yaml_and_recovers_after_v1_refusal(monkeypatch):
    def forbidden_yaml(*args, **kwargs):
        pytest.fail("server must not parse client YAML")

    monkeypatch.setattr(yaml, "safe_load", forbidden_yaml)
    calls = []

    def search(**kwargs):
        calls.append(kwargs)
        return {"results": []}

    owner = search_owner.SearchOwner(search, scope=SearchScope())
    # Harmless merge fixture: the former format is refused before any YAML load.
    config = "base: &base {wing: other}\n<<: *base\n"
    old = ":".join(["mempalace-project-v1", b"app".hex(), "", config.encode().hex()])
    request = {"id": "old", "arguments": {"query": "x"}, "project_identity": old}
    assert json.loads(owner.execute(request))["result"]["error_code"] == "project_unresolved"
    assert calls == []
    request["project_identity"] = encode_identity("app", wing=config)
    owner.execute(request)
    assert len(calls) == 1
    request["project_identity"] = encode_identity("app")
    assert json.loads(owner.execute(request))["result"] == {"results": []}
    assert calls[-1]["allowed_wings"] == {"app"}
