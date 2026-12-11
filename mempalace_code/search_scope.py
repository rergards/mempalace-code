"""Bounded project facts and server-owned wing policy for search-only sessions."""

from __future__ import annotations

import argparse
import json
import subprocess
import unicodedata
from pathlib import Path

from .mining.projects import (
    classify_project_root,
    configured_wing,
    derive_wing_from_facts,
    resolve_wing_for_project,
)
from .source_io import read_regular_bytes

IDENTITY_VERSION = "mempalace-project-v2"
IDENTITY_BYTES = 10 * 1024
POLICY_BYTES = 64 * 1024


class ScopeError(ValueError):
    """A safe, content-free refusal code."""


def _text(value: object, limit: int) -> str:
    if not isinstance(value, str) or len(value.encode("utf-8")) > limit or "\x00" in value:
        raise ValueError("invalid text")
    return value


def encode_identity(folder: str, origin: str = "", wing: str = "", kind: str = "plain") -> str:
    return ":".join(
        [IDENTITY_VERSION, *(value.encode("utf-8").hex() for value in (folder, origin, wing)), kind]
    )


def identity_wing(identity: str | None) -> str:
    """Resolve bounded scalar facts; client YAML is never parsed by the server."""
    try:
        _text(identity, IDENTITY_BYTES)
        assert identity is not None
        version, folder_hex, origin_hex, wing_hex, kind = identity.split(":")
        if version != IDENTITY_VERSION or kind not in {"plain", "dotnet", "resolved"}:
            raise ValueError("unknown identity format")
        folder, origin, wing = (
            bytes.fromhex(value).decode("utf-8") for value in (folder_hex, origin_hex, wing_hex)
        )
        _text(folder, 256)
        _text(origin, 4096)
        _text(wing, 256)
        if not folder.strip() or any(c in folder for c in "/\\\r\n"):
            raise ValueError("invalid root folder")
        if kind == "resolved":
            if not wing.strip():
                raise ValueError("missing resolved wing")
            return wing
        if not wing.strip():
            # Root solution selection needs .sln contents, absent from this wire contract.
            if kind == "dotnet":
                raise ValueError("solution facts unavailable")
            return derive_wing_from_facts(folder, origin)
        return configured_wing({"wing": wing, "dotnet_structure": kind == "dotnet"})
    except (ValueError, TypeError, UnicodeError) as exc:
        raise ScopeError("project_unresolved") from exc


def local_identity(cwd: Path | None = None) -> str:
    """Find the nearest initialized/project root, including git worktrees, from cwd."""
    path = (cwd or Path.cwd()).resolve()
    try:
        for root in (path, *path.parents):
            kind, markers = classify_project_root(root)
            if kind == "parent":
                continue
            if kind != "initialized" and markers == [".git"]:
                result = subprocess.run(
                    ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if result.returncode or Path(result.stdout.strip()).resolve() != root:
                    return ""
            # Mining normalization is not idempotent for every Unicode input.
            # Carry its selected name verbatim rather than treating it as a declaration.
            wing = resolve_wing_for_project(str(root))
            return encode_identity(root.name, wing=wing, kind="resolved")
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return ""


def _wing_list(value: object) -> list[str]:
    if not isinstance(value, list) or len(value) > 256:
        raise ValueError("invalid wing list")
    for wing in value:
        _text(wing, 256)
        if not wing.strip() or any(unicodedata.category(c) == "Cc" for c in wing):
            raise ValueError("invalid wing")
    return value


class SearchScope:
    """Read only the server-selected policy, once per request; never trust client relations."""

    def __init__(self, config_path: Path | None = None):
        self.config_path = config_path

    def allowed_wings(self, identity: str | None) -> frozenset[str]:
        own = identity_wing(identity)
        try:
            data = {}
            if self.config_path is not None:
                raw = read_regular_bytes(self.config_path, max_bytes=POLICY_BYTES + 1)
                if len(raw) > POLICY_BYTES:
                    raise ValueError("oversize policy")
                data = json.loads(raw)
            if not isinstance(data, dict) or set(data) - {
                "version",
                "related_wing_groups",
                "allowed_wings",
            }:
                raise ValueError("invalid policy")
            if self.config_path is not None and (
                type(data.get("version")) is not int or data["version"] != 1
            ):
                raise ValueError("invalid version")
            groups = data.get("related_wing_groups", [])
            if not isinstance(groups, list) or len(groups) > 256:
                raise ValueError("invalid groups")
            allowed = {own}
            for group in groups:
                wings = _wing_list(group)
                if own in wings:
                    allowed.update(wings)
            if "allowed_wings" in data:
                allowed.intersection_update(_wing_list(data["allowed_wings"]))
            return frozenset(allowed)
        except (OSError, ValueError, TypeError, UnicodeError, RecursionError) as exc:
            raise ScopeError("scope_unavailable") from exc


def _absolute_policy_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("search scope policy requires an absolute server path")
    return path


def add_scope_arguments(parser) -> None:
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--project-scope",
        action="store_true",
        help="Require project scoping (cwd discovery for stdio sessions)",
    )
    group.add_argument(
        "--project-identity", help="Bounded mempalace-project-v2 scalar client facts"
    )
    parser.add_argument(
        "--search-scope-config",
        type=_absolute_policy_path,
        help="Absolute server-owned JSON wing policy",
    )
