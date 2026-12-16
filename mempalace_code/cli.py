#!/usr/bin/env python3
"""
MemPalace — Give your AI a memory. No API key required.

Two ways to ingest:
  Projects:      mempalace-code mine ~/projects/my_app          (code, docs, notes)
  Conversations: mempalace-code mine ~/chats/ --mode convos     (Claude, ChatGPT, Slack)

Same palace. Same search. Different ingest strategies.

Commands:
    mempalace-code init <dir>                  Detect rooms from folder structure
    mempalace-code split <dir>                 Split concatenated mega-files into per-session files
    mempalace-code mine <dir>                  Mine project files (default)
    mempalace-code mine <dir> --mode convos    Mine conversation exports
    mempalace-code mine-all <parent-dir>       Mine all projects in a directory
    mempalace-code watch <parent-dir>          Watch all projects for changes, re-mine automatically
    mempalace-code watch <parent-dir> schedule Print launchd/cron snippet for watch daemon
    mempalace-code search "query"              Literal and semantic search of stored text
    mempalace-code wake-up                     Show L0 + L1 wake-up context
    mempalace-code wake-up --wing my_app       Wake-up for a specific project
    mempalace-code status                      Show what's been filed
    mempalace-code status --summary            Bounded agent-facing status (drawer/wing/room-pair counts + storage)
    mempalace-code health [--json]             Probe palace for fragment corruption
    mempalace-code cleanup [--older-than-days N] [--unsafe-now] [--dry-run] [--json]  Reclaim stale Lance versions
    mempalace-code repair [--rollback] [--dry-run] [--salvage]  Repair palace (rollback or full rebuild)
    mempalace-code backup [--out FILE]         Snapshot palace to a .tar.gz archive
    mempalace-code restore FILE [--force] [--kg-path PATH]  Restore palace from a .tar.gz archive
    mempalace-code agent-plugin path          Print the installed Agent Plugin directory
    mempalace-code update status                Inspect explicit upgrade eligibility and provenance
    mempalace-code update apply --yes           Apply an opt-in supported-install upgrade
    mempalace-code wing-migration qualify --mode synthetic  Qualify copy migration operator
    mempalace-code diary write --agent <name> --entry "<text>"  Write a diary entry

Examples:
    mempalace-code init ~/projects/my_app
    mempalace-code mine ~/projects/my_app
    mempalace-code mine ~/chats/claude-sessions --mode convos
    mempalace-code search "why did we switch to GraphQL"
    mempalace-code search "pricing discussion" --wing my_app --room costs
    mempalace-code diary write --agent claude-code --entry "Finished feature X" --topic dev
"""

import argparse
import gc
import shlex
import sys
from pathlib import Path

from .cli_commands.agent_plugin import cmd_agent_plugin
from .cli_commands.alias import cmd_install_alias, install_legacy_alias, main_alias
from .cli_commands.backup_restore import cmd_backup, cmd_restore
from .cli_commands.diary import cmd_diary
from .cli_commands.export_import import cmd_export, cmd_import
from .cli_commands.ingest import (
    cmd_init,
    cmd_mine,
    cmd_mine_all,
    cmd_onboarding,
    cmd_split,
    cmd_status,
)
from .cli_commands.maintenance import cmd_cleanup, cmd_health, cmd_migrate_storage, cmd_repair
from .cli_commands.model import cmd_fetch_model, fetch_model
from .cli_commands.preflight import cmd_preflight
from .cli_commands.query import (
    cmd_compress,
    cmd_read,
    cmd_search,
    cmd_wakeup,
    search_results_count,
)
from .cli_commands.update import cmd_update
from .cli_commands.version_check import cmd_version_check
from .cli_commands.watch import cmd_watch
from .cli_commands.wing_migration import cmd_wing_migration
from .config import expand_palace_path
from .knowledge_graph import KnowledgeGraphUnavailableError
from .mining.projects import InvalidProjectConfigError
from .storage import (
    CHROMA_RUNTIME_RETIRED_MESSAGE,
    CanonicalModelCacheError,
    ChromaRuntimeRetiredError,
    PalaceReadError,
)
from .version import __version__

# Re-export for backward compatibility (tests and downstream direct imports).
__all__ = [
    "main",
    "main_alias",
    "install_legacy_alias",
    "fetch_model",
]


def _positive_int(value: str) -> int:
    """Argparse type that rejects integers below 1 at parse time."""
    try:
        v = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a valid integer")
    if v < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {v}")
    return v


def _non_negative_int(value: str) -> int:
    """Argparse type that rejects negative integers at parse time."""
    try:
        v = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a valid integer")
    if v < 0:
        raise argparse.ArgumentTypeError(f"must be >= 0, got {v}")
    return v


def _hoist_palace_before_subcommand(argv: list) -> list:
    """Return argv with --palace VALUE moved before the first subcommand token.

    Argparse only recognises root-level options before the subcommand name.
    This lets users write either form without ambiguity:
        mempalace-code --palace /p status        (already works)
        mempalace-code status --palace /p        (normalised here)

    Repeated identical values normalise idempotently (both space and ``=``
    forms).  Conflicting values produce a concise argparse-style error on
    stderr and exit 2 before any dispatch or palace mutation.  A bare
    ``--palace`` with no following value, and a ``--palace`` whose immediate
    successor starts with ``-``, are missing-value errors (exit 2); the
    successor is never treated as a path.  An empty value (``--palace ""``,
    e.g. from an unset shell variable) is rejected rather than silently
    meaning the default palace.  Tokens at or after the POSIX ``--``
    end-of-options sentinel are preserved verbatim and never scanned for
    ``--palace``; the ``=`` form is always safe for paths that contain
    hyphens or spaces.
    """
    seen_values: list[str] = []
    rest: list[str] = []
    i = 0
    while i < len(argv):
        token = argv[i]
        if token == "--":
            # End-of-options sentinel: preserve this and all remaining tokens verbatim.
            rest.extend(argv[i:])
            break
        elif token == "--palace" and i + 1 < len(argv) and not argv[i + 1].startswith("-"):
            val = argv[i + 1]
            if val not in seen_values:
                seen_values.append(val)
            i += 2
        elif token == "--palace":
            # Missing value (argv end) or an option flag instead of a path: bounded error.
            sys.stderr.write("error: argument --palace: expected one argument\n")
            raise SystemExit(2)
        elif token.startswith("--palace="):
            val = token[len("--palace=") :]
            if val not in seen_values:
                seen_values.append(val)
            i += 1
        else:
            rest.append(token)
            i += 1

    if not seen_values:
        return argv

    if any(not value.strip() for value in seen_values):
        sys.stderr.write(
            "error: argument --palace: expected a non-empty path "
            "(is the shell variable holding the palace path unset?)\n"
        )
        raise SystemExit(2)

    if len(seen_values) > 1:
        sys.stderr.write(
            "error: --palace: conflicting values given: "
            + ", ".join(repr(v) for v in seen_values)
            + "\n"
        )
        raise SystemExit(2)

    return ["--palace", seen_values[0]] + rest


def _subcommands(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def _print_topic_help(
    parser: argparse.ArgumentParser,
    p_help: argparse.ArgumentParser,
    p_wing_migration: argparse.ArgumentParser,
    topic: list[str],
) -> None:
    """Print the help of the (sub)command *topic* names, as ``<topic> --help`` would."""
    current = parser
    path: list[str] = []
    for token in topic:
        if current is p_wing_migration:
            break
        choices = _subcommands(current)
        if token not in choices:
            if not path:
                p_help.error(
                    f"unknown command {token!r}; run 'mempalace-code help' to list commands"
                )
            named = " ".join(path)
            listing = f"run 'mempalace-code help {named}' to list its subcommands"
            if not choices:
                listing = f"'{named}' has no subcommands; run 'mempalace-code help {named}'"
            p_help.error(f"unknown subcommand {token!r} for '{named}'; {listing}")
        current = choices[token]
        path.append(token)
    if current is p_wing_migration:
        # The operator owns its own parser; its help lists every action.
        from .wing_migration import main as wing_migration_main

        try:
            wing_migration_main([*topic[len(path) :], "--help"])
        except SystemExit as exc:
            if exc.code not in (0, None):
                raise
        return
    current.print_help()


def main(prog: str | None = None):
    """Run the CLI; ``prog`` overrides the argv[0]-derived command name in help and --version."""
    from ._stdio import configure_windows_stdio

    configure_windows_stdio()

    parser = argparse.ArgumentParser(
        prog=prog,
        description="MemPalace — Give your AI a memory. No API key required.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--palace",
        default=None,
        help="Where the palace lives (default: from ~/.mempalace/config.json or ~/.mempalace/palace)",
    )

    sub = parser.add_subparsers(dest="command")

    # help
    p_help = sub.add_parser("help", help="Show help for mempalace-code or for one command")
    p_help.add_argument(
        "topic",
        nargs="*",
        help="Command (and subcommand) to show help for, e.g. 'mine' or 'update status'",
    )

    # init
    p_init = sub.add_parser("init", help="Detect rooms from your folder structure")
    p_init.add_argument("dir", help="Project directory to set up")
    p_init.add_argument(
        "--yes",
        action="store_true",
        help=(
            "Accept detected rooms and entities without prompting "
            "(init is non-interactive by default; overrides --interactive)"
        ),
    )
    p_init.add_argument(
        "--interactive",
        action="store_true",
        help="Prompt to review, edit, or add rooms before saving mempalace.yaml (needs a terminal)",
    )
    p_init.add_argument(
        "--force",
        action="store_true",
        help=(
            "Regenerate rooms in an existing mempalace.yaml; keeps its wing and other "
            "settings and backs the old file up first"
        ),
    )
    p_init.add_argument(
        "--detect-entities",
        action="store_true",
        help="Opt in to heuristic people/project detection during init",
    )
    p_init.add_argument(
        "--skip-model-download",
        action="store_true",
        dest="skip_model_download",
        help="Skip automatic embedding model cache/verify step (run 'fetch-model' later)",
    )

    # onboarding
    p_onboarding = sub.add_parser(
        "onboarding",
        help=(
            "Record people and projects (entity registry, AAAK codes), plus reference notes, "
            "interactively"
        ),
    )
    p_onboarding.add_argument(
        "dir", help="Directory to scan for more names if you accept the optional scan"
    )

    # mine
    p_mine = sub.add_parser("mine", help="Mine files into the palace")
    p_mine.add_argument(
        "dir", help="Directory to mine (with --mode convos, also one transcript file)"
    )
    p_mine.add_argument(
        "--mode",
        choices=["projects", "convos"],
        default="projects",
        help="Ingest mode: 'projects' for code/docs (default), 'convos' for chat exports",
    )
    p_mine.add_argument(
        "--wing",
        default=None,
        help=(
            "Wing name, normalized like 'wing:' in mempalace.yaml (lowercase, spaces to _, "
            "punctuation dropped; default: 'wing:' in mempalace.yaml, else the "
            "repository/directory name)"
        ),
    )
    p_mine.add_argument(
        "--no-gitignore",
        action="store_true",
        help="Don't respect .gitignore files when scanning project files",
    )
    p_mine.add_argument(
        "--include-ignored",
        action="append",
        default=[],
        help="Always scan these project-relative paths even if ignored; repeat or pass comma-separated paths",
    )
    p_mine.add_argument(
        "--agent",
        default="mempalace",
        help="Your name — recorded on every drawer (default: mempalace)",
    )
    p_mine.add_argument(
        "--limit", type=_non_negative_int, default=0, help="Max files to process (0 = all)"
    )
    p_mine.add_argument(
        "--dry-run", action="store_true", help="Show what would be filed without filing"
    )
    p_mine.add_argument(
        "--full",
        action="store_true",
        help=(
            "Force full rebuild — re-mine all files even if content is unchanged; with "
            "--mode convos, also remove the drawers of transcripts no longer on disk"
        ),
    )
    p_mine.add_argument(
        "--extract",
        choices=["exchange", "general"],
        default="exchange",
        help=(
            "Extraction strategy for convos mode: 'exchange' (default, verbatim) or "
            "'general' (classified excerpts stored next to the exchange drawers: "
            "decision, preference, milestone, problem by default)"
        ),
    )
    p_mine.add_argument(
        "--include-emotional",
        action="store_true",
        help="Opt in to emotional memories for --mode convos --extract general",
    )
    spellcheck_group = p_mine.add_mutually_exclusive_group()
    spellcheck_group.add_argument(
        "--spellcheck",
        dest="spellcheck",
        action="store_true",
        default=None,
        help="Deprecated no-op: mined text is always stored verbatim (prints a notice)",
    )
    spellcheck_group.add_argument(
        "--no-spellcheck",
        dest="spellcheck",
        action="store_false",
        help="Deprecated no-op kept for compatibility (spellcheck is always off)",
    )
    p_mine.add_argument(
        "--watch",
        action="store_true",
        help=(
            "Watch for file changes and re-mine automatically (requires mempalace-code[watch]). "
            "Incompatible with --dry-run, --full, --limit, and --mode convos."
        ),
    )

    # mine-all
    p_mine_all = sub.add_parser(
        "mine-all", help="Mine all projects in a parent directory (one wing per project)"
    )
    p_mine_all.add_argument("dir", help="Parent directory containing project subdirectories")
    p_mine_all.add_argument(
        "--dry-run",
        action="store_true",
        help="List detected projects and derived wing names without mining",
    )
    p_mine_all.add_argument(
        "--force",
        action="store_true",
        help="Deprecated — mine-all now syncs all wings incrementally by default; accepted for compatibility",
    )
    p_mine_all.add_argument(
        "--new-only",
        dest="new_only",
        action="store_true",
        help="Skip projects whose wing already exists in the palace (old default behavior)",
    )
    p_mine_all.add_argument(
        "--no-gitignore",
        action="store_true",
        help="Don't respect .gitignore files when scanning project files",
    )
    p_mine_all.add_argument(
        "--include-ignored",
        action="append",
        default=[],
        help="Always scan these project-relative paths even if ignored",
    )
    p_mine_all.add_argument(
        "--agent",
        default="mempalace",
        help="Name recorded on every drawer (default: mempalace)",
    )

    # search
    p_search = sub.add_parser(
        "search",
        help="Literal and semantic search of stored text",
        description=(
            "Semantic search returns verbatim stored text. Up to two whole-query "
            "literal matches can lead even at low cosine similarity. Use a code identifier like "
            "job_id, a path or a labeled diagnostic. Include double quotes in the query "
            "for a plain word or phrase. Unquoted prose uses semantic search. "
            "Results describe the indexed copy. Verify freshness separately."
        ),
    )
    p_search.add_argument("query", help="What to search for")
    p_search.add_argument(
        "--wing",
        default=None,
        help=(
            "Limit to one project (wing) — validated against the palace taxonomy; "
            "an unknown wing exits with status 2 and advisory suggestions"
        ),
    )
    p_search.add_argument(
        "--room",
        default=None,
        help=(
            "Limit to one room — validated against the palace taxonomy; "
            "an unknown room exits with status 2 and advisory suggestions"
        ),
    )
    p_search.add_argument(
        "--results", type=search_results_count, default=5, help="Number of results (1-50)"
    )
    search_format = p_search.add_mutually_exclusive_group()
    search_format.add_argument(
        "--compact",
        action="store_true",
        help="Print bounded 300-character previews with read recovery commands",
    )
    search_format.add_argument(
        "--json",
        action="store_true",
        help=(
            "Emit one JSON object with literal_evidence and hits containing id, source_file, "
            "line_range, cosine similarity, "
            "text, provenance and optional literal_match (field, exact_case and line when known)"
        ),
    )

    # read
    p_read = sub.add_parser(
        "read",
        help=(
            "Print stored source lines for a file and line range (project files; "
            "conversation drawers have no line ranges)"
        ),
    )
    p_read.add_argument(
        "source_file",
        help=(
            "Source file to read — the exact stored path from search output, "
            "a symlinked or non-normalized spelling of it, "
            "or a unique basename/suffix within the wing (e.g. 'auth.py' or 'src/auth.py'). "
            "macOS /var and /private/var spellings are treated as equivalent."
        ),
    )
    p_read.add_argument(
        "--start", type=int, required=True, help="First line to include (1-indexed)"
    )
    p_read.add_argument("--end", type=int, required=True, help="Last line to include (1-indexed)")
    p_read.add_argument(
        "--wing",
        default=None,
        help=(
            "Filter to a specific wing (optional) — validated against the palace taxonomy; "
            "an unknown wing exits with status 2 and advisory suggestions"
        ),
    )

    # compress
    p_compress = sub.add_parser(
        "compress",
        help=(
            "Print lossy AAAK Dialect summaries of drawers (read-only: drawers keep their "
            "verbatim text)"
        ),
    )
    p_compress.add_argument("--wing", default=None, help="Wing to summarize (default: all wings)")
    p_compress.add_argument(
        "--dry-run",
        action="store_true",
        help="Accepted for compatibility; compress never stores anything. With --recover-from, "
        "preview the recovery without writing",
    )
    p_compress.add_argument(
        "--config",
        default=None,
        help='Entity config JSON: the {"people": [...], "projects": [...]} entities.json '
        'written by init --detect-entities, or {"entities": {"Alice": "ALC"}}',
    )
    p_compress.add_argument(
        "--recover-from",
        default=None,
        metavar="ARCHIVE",
        help="Restore the verbatim text of drawers that compress before 1.15.0 overwrote "
        "with AAAK, from this backup archive (see backup list)",
    )

    # wake-up
    p_wakeup = sub.add_parser(
        "wake-up",
        help="Print L0 + L1 wake-up context (~600-900 tokens) on stdout; token estimate on stderr",
    )
    p_wakeup.add_argument("--wing", default=None, help="Wake-up for a specific project/wing")

    # split
    p_split = sub.add_parser(
        "split",
        help="Split concatenated transcript mega-files into per-session files (run before mine)",
        description=(
            "Split Claude Code terminal transcripts holding several sessions into one file "
            "per session. Every line is kept. Each split original is renamed to "
            "<name>.mega_backup next to the source (kept, not mined), also with --output-dir; "
            "an existing backup is never replaced (<name>.1.mega_backup). A split that fails "
            "midway removes the files it wrote and leaves the original in place."
        ),
    )
    p_split.add_argument(
        "dir",
        help="Directory whose top-level .txt files are scanned, or one transcript file",
    )
    p_split.add_argument(
        "--output-dir",
        default=None,
        help="Write split files here (default: same directory as source files)",
    )
    p_split.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be split without writing files",
    )
    p_split.add_argument(
        "--min-sessions",
        type=int,
        default=2,
        help="Only split files containing at least N sessions (default: 2)",
    )

    # diary
    p_diary = sub.add_parser("diary", help="Diary commands")
    diary_sub = p_diary.add_subparsers(dest="diary_command")

    p_diary_write = diary_sub.add_parser("write", help="Write a diary entry")
    p_diary_write.add_argument("--agent", required=True, help="Agent name (e.g. claude-code)")
    p_diary_write.add_argument(
        "--entry", required=True, help="Diary content (verbatim except recognized credentials)"
    )
    p_diary_write.add_argument("--topic", default="general", help="Topic tag (default: general)")
    p_diary_write.add_argument(
        "--wing", default=None, help="Override target wing (default: wing_<agent>)"
    )

    # migrate-storage
    p_migrate = sub.add_parser(
        "migrate-storage",
        help="Explain the retired ChromaDB migration recovery path",
        description=CHROMA_RUNTIME_RETIRED_MESSAGE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_migrate.add_argument("src_palace", nargs="?", help="Ignored legacy source path")
    p_migrate.add_argument("dst_palace", nargs="?", help="Ignored legacy destination path")
    p_migrate.add_argument(
        "--backup-dir",
        default=None,
        help="Ignored legacy option",
    )
    p_migrate.add_argument(
        "--force",
        action="store_true",
        help="Ignored legacy option",
    )
    p_migrate.add_argument(
        "--embed-model",
        default=None,
        help="Ignored legacy option",
    )
    p_migrate.add_argument(
        "--verify",
        action="store_true",
        help="Ignored legacy option",
    )

    # health
    p_health = sub.add_parser(
        "health",
        help="Probe palace for fragment-missing or read errors",
    )
    p_health.add_argument(
        "--json",
        action="store_true",
        help="Emit raw JSON report instead of human-readable output",
    )

    # cleanup
    p_cleanup = sub.add_parser(
        "cleanup",
        help="Reclaim disk space from stale Lance versions (LanceDB palaces only)",
    )
    p_cleanup.add_argument(
        "--older-than-days",
        type=int,
        default=7,
        dest="older_than_days",
        metavar="DAYS",
        help="Remove versions older than this many days (default: 7)",
    )
    p_cleanup.add_argument(
        "--unsafe-now",
        action="store_true",
        dest="unsafe_now",
        help=(
            "Remove ALL stale versions immediately (cleanup_older_than=0, delete_unverified=True). "
            "Only safe when no other writer process is active."
        ),
    )
    p_cleanup.add_argument(
        "--dry-run",
        action="store_true",
        dest="dry_run",
        help="List the versions cleanup would remove and the reclaimable bytes; change nothing",
    )
    p_cleanup.add_argument(
        "--json",
        action="store_true",
        help="Emit raw JSON result instead of human-readable output",
    )

    # repair
    p_repair = sub.add_parser(
        "repair",
        help=(
            "Rebuild the palace drawer table from stored data; stops without changes "
            "if any drawer is unreadable"
        ),
    )
    p_repair.add_argument(
        "--rollback",
        action="store_true",
        help=(
            "Roll back to the most recent healthy version instead of rebuilding; "
            "a healthy palace is left unchanged (never falls back to a full rebuild)"
        ),
    )
    p_repair.add_argument(
        "--dry-run",
        action="store_true",
        dest="dry_run",
        help="With --rollback: show the candidate version and rows that would be lost",
    )
    p_repair.add_argument(
        "--salvage",
        action="store_true",
        help=(
            "Full rebuild only: rebuild from the readable drawers when some are unreadable; "
            "unreadable drawers stay only in the pre-repair copy"
        ),
    )

    # status
    p_status = sub.add_parser("status", help="Show what's been filed")
    p_status.add_argument(
        "--summary",
        action="store_true",
        help=(
            "Print only bounded metrics (drawer/wing/room-pair counts plus storage/version "
            "metrics) instead of the full wing/room inventory — for agent-facing CLI discovery"
        ),
    )

    # install-alias
    p_alias = sub.add_parser(
        "install-alias",
        help="Create optional `mempalace` alias when that command name is unused",
    )
    p_alias.add_argument(
        "--target-dir",
        default=None,
        help="Directory where the alias should be created (default: next to mempalace-code)",
    )

    # agent-plugin
    p_agent_plugin = sub.add_parser(
        "agent-plugin",
        help="Agent Plugin package helpers",
    )
    agent_plugin_sub = p_agent_plugin.add_subparsers(dest="agent_plugin_command")
    p_agent_plugin_path = agent_plugin_sub.add_parser(
        "path",
        help="Print the installed Agent Plugin directory",
    )
    p_agent_plugin_path.add_argument(
        "--json",
        action="store_true",
        help="Emit a JSON object with the plugin path",
    )

    # fetch-model
    p_fetch = sub.add_parser("fetch-model", help="Cache or verify the embedding model (~80 MB)")
    p_fetch.add_argument(
        "--model",
        default=None,
        help="Model name (default: all-MiniLM-L6-v2)",
    )
    p_fetch.add_argument(
        "--force",
        action="store_true",
        help="Re-download even if already cached",
    )

    # watch
    p_watch = sub.add_parser(
        "watch",
        help="Watch an initialized project or parent directory for changes and re-mine automatically",
    )
    p_watch.add_argument(
        "dir",
        help=(
            "Initialized project directory (watches that project directly) or "
            "parent directory containing initialized project subdirectories"
        ),
    )
    p_watch.add_argument(
        "--no-gitignore",
        action="store_true",
        help="Don't respect .gitignore files when scanning project files",
    )
    p_watch.add_argument(
        "--agent",
        default="mempalace",
        help="Name recorded on every drawer (default: mempalace)",
    )
    p_watch.add_argument(
        "--on-save",
        action="store_true",
        help="Re-mine on every file save instead of only on git commits (noisier)",
    )
    watch_sub = p_watch.add_subparsers(dest="watch_command")

    # watch status
    watch_sub.add_parser(
        "status",
        help="Print disk-budget summary and launchd state for the watch daemon",
    )

    # watch schedule
    p_watch_schedule = watch_sub.add_parser(
        "schedule",
        help="Print a scheduler snippet (launchd plist or cron line) for the watch daemon",
    )
    p_watch_schedule.add_argument(
        "--install",
        action="store_true",
        help="(Accepted but rejected with an explanation — owner action required)",
    )

    # backup
    p_backup = sub.add_parser(
        "backup",
        help="Palace backup commands: create, list, schedule",
    )
    # Top-level --out for back-compat: 'mempalace-code backup --out X' still works.
    # Its own dest lets cmd_backup reject it where it would be ignored or conflict.
    p_backup.add_argument(
        "--out",
        dest="group_out",
        default=None,
        metavar="FILE",
        help="Same as 'backup create --out'; only valid with no subcommand or with 'create'",
    )
    backup_sub = p_backup.add_subparsers(dest="backup_command")

    # backup create
    p_backup_create = backup_sub.add_parser(
        "create",
        help="Create a .tar.gz snapshot of the palace (lance data + KG + metadata)",
    )
    p_backup_create.add_argument(
        "--out",
        default=argparse.SUPPRESS,
        metavar="FILE",
        help=(
            "Output .tar.gz path; never overwritten "
            "(default: <palace_parent>/backups/<palace_name>/<kind_prefix><ts>.tar.gz)"
        ),
    )
    p_backup_create.add_argument(
        "--kind",
        choices=["manual", "scheduled", "pre_optimize"],
        default="manual",
        help="Backup kind — affects filename prefix and retention bucket (default: manual)",
    )

    # backup list
    p_backup_list = backup_sub.add_parser(
        "list",
        help="List existing backup archives",
    )
    p_backup_list.add_argument(
        "--dir",
        default=None,
        metavar="PATH",
        help="Include an extra directory in backup discovery (e.g. a legacy CWD backup location)",
    )
    p_backup_list.add_argument(
        "--json",
        action="store_true",
        help="Emit the archive list as JSON",
    )

    # backup schedule
    p_backup_schedule = backup_sub.add_parser(
        "schedule",
        help="Print a scheduler snippet (launchd plist or cron line) for scheduled backups",
    )
    p_backup_schedule.add_argument(
        "--freq",
        required=True,
        choices=["daily", "weekly", "hourly"],
        help="Backup frequency",
    )
    p_backup_schedule.add_argument(
        "--install",
        action="store_true",
        help="(Accepted but rejected with an explanation — owner action required)",
    )

    # restore
    p_restore = sub.add_parser(
        "restore",
        help="Restore a palace from a .tar.gz backup archive",
    )
    p_restore.add_argument("archive", help="Path to the .tar.gz backup archive")
    p_restore.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing non-empty palace",
    )
    p_restore.add_argument(
        "--kg-path",
        metavar="PATH",
        default=None,
        help=(
            "Destination for the restored knowledge-graph SQLite file. "
            "Defaults to <palace>/knowledge_graph.sqlite3 of the selected palace "
            "(--palace, or the configured palace). Use this flag to override it."
        ),
    )

    # export
    p_export = sub.add_parser("export", help="Export drawers (and KG) to a JSONL file for backup")
    p_export.add_argument(
        "--out",
        required=True,
        metavar="FILE",
        help="Output JSONL file path; never overwritten (use '-' for stdout)",
    )
    p_export.add_argument(
        "--only-manual",
        action="store_true",
        help="Export only manually-added drawers (chunker_strategy in manual_v1, diary_v1)",
    )
    p_export.add_argument("--wing", default=None, help="Limit export to one wing")
    p_export.add_argument("--room", default=None, help="Limit export to one room")
    p_export.add_argument(
        "--since",
        default=None,
        metavar="DATE",
        help="Export only drawers filed on or after this ISO date (e.g. 2026-01-01)",
    )
    p_export.add_argument("--with-kg", action="store_true", help="Include KG triples in export")
    p_export.add_argument(
        "--with-embeddings",
        action="store_true",
        help="Include raw embedding vectors (larger file)",
    )

    # import
    p_import = sub.add_parser("import", help="Import drawers (and KG) from a JSONL export file")
    p_import.add_argument("jsonl_file", help="JSONL export file to import (use '-' for stdin)")
    p_import.add_argument(
        "--skip-dedup",
        action="store_true",
        help=(
            "Skip only the same-wing exact-text check; records whose id is already stored "
            "or repeats in the file are still skipped"
        ),
    )
    p_import.add_argument("--skip-kg", action="store_true", help="Skip KG triple import")
    p_import.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be imported without writing anything",
    )
    p_import.add_argument(
        "--wing-override",
        default=None,
        metavar="WING",
        help="Override the wing for all imported drawers",
    )

    # preflight
    p_preflight = sub.add_parser("preflight", help="Preflight checks for operator commands")
    preflight_sub = p_preflight.add_subparsers(dest="preflight_command")

    # preflight mirror
    p_preflight_mirror = preflight_sub.add_parser(
        "mirror",
        help=(
            "Inspect an rsync command for MemPalace state-directory mirror risks "
            "without executing it"
        ),
    )
    p_preflight_mirror.add_argument(
        "--command",
        required=True,
        dest="inspect",
        metavar="CMD",
        help="rsync command string to inspect (quoted; never executed)",
    )
    p_preflight_mirror.add_argument(
        "--json",
        action="store_true",
        help="Emit a JSON object instead of human-readable output",
    )

    # version-check
    p_vc = sub.add_parser(
        "version-check",
        help="Manage opt-in periodic new-version checks (contacts PyPI for package metadata only)",
    )
    vc_group = p_vc.add_mutually_exclusive_group()
    vc_group.add_argument(
        "--enable",
        action="store_true",
        help="Enable periodic version checks",
    )
    vc_group.add_argument(
        "--disable",
        action="store_true",
        help="Disable periodic version checks (suppress future prompts)",
    )
    vc_group.add_argument(
        "--check-now",
        dest="check_now",
        action="store_true",
        help="Check for a newer version right now (contacts PyPI; ignores interval)",
    )
    vc_group.add_argument(
        "--status",
        action="store_true",
        help="Show current version-check settings without contacting PyPI (default action)",
    )

    # update — all package, service, and timer mutation requires --yes in the handler.
    p_update = sub.add_parser(
        "update",
        help="Inspect or explicitly apply a safe upgrade for supported isolated installs",
    )
    update_sub = p_update.add_subparsers(dest="update_command")
    for name, help_text in (
        ("status", "Show eligibility, provenance, installer, watcher, and scheduler state"),
        ("check", "Refresh canonical PyPI release provenance without installing"),
    ):
        update_parser = update_sub.add_parser(name, help=help_text)
        update_parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_update_apply = update_sub.add_parser(
        "apply", help="Apply an explicit supported-install upgrade"
    )
    p_update_apply.add_argument(
        "--yes", action="store_true", help="Confirm package and service mutation"
    )
    p_update_apply.add_argument("--scheduled", action="store_true", help=argparse.SUPPRESS)
    p_update_apply.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_update_scheduler = update_sub.add_parser(
        "scheduler", help="Manage the opt-in systemd-user timer"
    )
    scheduler_sub = p_update_scheduler.add_subparsers(dest="scheduler_command")
    p_update_scheduler_status = scheduler_sub.add_parser("status", help="Show timer state")
    p_update_scheduler_status.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON"
    )
    p_update_scheduler_render = scheduler_sub.add_parser(
        "render", help="Print deterministic user-unit files"
    )
    p_update_scheduler_render.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON"
    )
    for name, help_text in (
        ("install", "Write and enable the systemd-user update timer"),
        ("remove", "Disable the systemd-user update timer"),
    ):
        scheduler_parser = scheduler_sub.add_parser(name, help=help_text)
        scheduler_parser.add_argument(
            "--yes", action="store_true", help="Confirm systemd-user mutation"
        )
        scheduler_parser.add_argument(
            "--json", action="store_true", help="Emit machine-readable JSON"
        )

    # The operator owns its own parser: pass every token, including --help, through
    # so `wing-migration --help` lists its actions ('+' is never a prefix here).
    p_wing_migration = sub.add_parser(
        "wing-migration",
        help="Run receipt-bound wing migration on disposable or owner-authorized copies",
        add_help=False,
        prefix_chars="+",
    )
    p_wing_migration.add_argument(
        "wing_migration_args",
        nargs=argparse.REMAINDER,
        help="Operator action and arguments",
    )

    args = parser.parse_args(_hoist_palace_before_subcommand(sys.argv[1:]))
    if args.palace is not None:
        # One normalizer for every palace path: '~' and relative paths resolve once here.
        args.palace = expand_palace_path(args.palace)

    if not args.command:
        parser.print_help()
        return

    if args.command == "help":
        _print_topic_help(parser, p_help, p_wing_migration, list(args.topic or []))
        return

    if args.command == "diary" and not args.diary_command:
        p_diary.print_help()
        sys.exit(2)

    if args.command == "diary":
        args._diary_parser = p_diary

    if args.command == "preflight" and not args.preflight_command:
        p_preflight.print_help()
        sys.exit(2)

    if args.command == "preflight":
        args._preflight_parser = p_preflight

    if args.command == "agent-plugin":
        args._agent_plugin_parser = p_agent_plugin

    if args.command == "update":
        args._update_parser = p_update
        args._scheduler_parser = p_update_scheduler

    if args.command == "mine" and args.include_emotional:
        if args.mode != "convos" or args.extract != "general":
            p_mine.error("--include-emotional requires --mode convos --extract general")

    dispatch = {
        "init": cmd_init,
        "onboarding": cmd_onboarding,
        "mine": cmd_mine,
        "mine-all": cmd_mine_all,
        "watch": cmd_watch,
        "split": cmd_split,
        "search": cmd_search,
        "read": cmd_read,
        "compress": cmd_compress,
        "wake-up": cmd_wakeup,
        "migrate-storage": cmd_migrate_storage,
        "health": cmd_health,
        "cleanup": cmd_cleanup,
        "repair": cmd_repair,
        "status": cmd_status,
        "diary": cmd_diary,
        "fetch-model": cmd_fetch_model,
        "install-alias": cmd_install_alias,
        "agent-plugin": cmd_agent_plugin,
        "backup": cmd_backup,
        "restore": cmd_restore,
        "export": cmd_export,
        "import": cmd_import,
        "version-check": cmd_version_check,
        "update": cmd_update,
        "preflight": cmd_preflight,
        "wing-migration": cmd_wing_migration,
    }

    # --- opt-in version-check hook ---
    # version-check command handles itself; all others may get a first-run prompt.
    if args.command not in ("version-check", "update", "agent-plugin", "wing-migration"):
        from .version import __version__ as _current_version
        from .version_check import (
            load_state,
            resolve_config,
            run_automatic_check,
            run_first_run_prompt,
            should_prompt_first_run,
        )

        _vc_config = resolve_config()
        _vc_state = load_state()

        if should_prompt_first_run(args.command, _vc_config):
            run_first_run_prompt(_vc_state)
            _vc_config = resolve_config()

    from .credentials import UnsafeCredentialError

    try:
        dispatch[args.command](args)
    except UnsafeCredentialError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
    except (
        ChromaRuntimeRetiredError,
        CanonicalModelCacheError,
        PalaceReadError,
        KnowledgeGraphUnavailableError,
    ) as exc:
        # Each message already names its recovery command; a traceback adds nothing.
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
    except InvalidProjectConfigError as exc:
        # A malformed mempalace.yaml is an expected user error, not a crash.
        print(f"Error: {exc}", file=sys.stderr)
        print(
            f"  Next: fix {exc.config_path}, or move it aside and regenerate it with: "
            f"mempalace-code init {shlex.quote(str(Path(exc.config_path).parent))}",
            file=sys.stderr,
        )
        raise SystemExit(2) from None
    except KeyboardInterrupt:
        # Commands flush and report their own partial progress before re-raising.
        print("\n  Stopped by Ctrl-C (exit 130).", file=sys.stderr)
        raise SystemExit(130) from None

    # Automatic check runs after the command succeeds; skipped on SystemExit.
    if (
        args.command not in ("version-check", "update", "agent-plugin", "wing-migration")
        and _vc_config.enabled
    ):  # type: ignore[possibly-undefined]  # reason: assigned conditionally via opt-in path; always set when enabled
        run_automatic_check(  # type: ignore[possibly-undefined]  # reason: assigned conditionally via opt-in path; always set when enabled
            _current_version,  # type: ignore[possibly-undefined]  # reason: assigned conditionally via opt-in path; always set when enabled
            _vc_config,
            _vc_state,  # type: ignore[possibly-undefined]  # reason: assigned conditionally via opt-in path; always set when enabled
        )


def _one_shot_main(prog: str | None = None):
    """Run one CLI process and collect unreachable native handles before shutdown."""
    try:
        # Plain main() keeps replaced or wrapped zero-argument entry points working.
        return main(prog=prog) if prog is not None else main()
    finally:
        gc.collect()


if __name__ == "__main__":
    _one_shot_main()
