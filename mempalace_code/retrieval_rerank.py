"""
retrieval_rerank.py — Deterministic reranker for code retrieval rows.

Promotes .csproj/.fsproj/.vbproj results for project-file intent queries and
symbol-matched results for symbol-intent queries. Public searches can also
promote whole-query literal matches.
"""

from __future__ import annotations

import os
import re
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Dict, Iterator, List

from .language_catalog import EXTENSION_LANG_MAP
from .mining.symbols import extract_symbol

_PROJECT_FILE_EXTS = frozenset({".csproj", ".fsproj", ".vbproj"})

# Single-token keywords (lowercased) that signal project-file intent
_PROJECT_INTENT_TOKENS = frozenset(
    {
        "packagereference",
        "projectreference",
        "targetframework",
        "nuget",
        "csproj",
        "fsproj",
        "vbproj",
        "sdk",
        "itemgroup",
        "propertygroup",
    }
)

# Two-word compounds that signal project-file intent (substring match on lowercased query)
_PROJECT_INTENT_BIGRAMS = frozenset(
    {
        "package reference",
        "project reference",
        "target framework",
    }
)

# Bonus magnitudes subtracted from L2 distance (larger = stronger promotion)
_PROJECT_FILE_BONUS = 0.50
_SOURCE_STEM_MATCH_BONUS = 0.20
_SYMBOL_MATCH_BONUS = 0.15


def _query_tokens(query: str) -> List[str]:
    """Return lowercased alphanumeric identifier tokens from a query string."""
    return [t.lower() for t in re.findall(r"[A-Za-z][A-Za-z0-9]*", query)]


def _source_stem(source_file: str) -> str:
    """Return the lowercased filename stem (no directory, no extension)."""
    name = source_file.rsplit("/", 1)[-1]
    if "." in name:
        name = name.rsplit(".", 1)[0]
    return name.lower()


def has_project_file_intent(query: str) -> bool:
    """Return True if the query concerns .NET project file build structure."""
    tokens = set(_query_tokens(query))
    if tokens & _PROJECT_INTENT_TOKENS:
        return True
    q_lower = query.lower()
    return any(bigram in q_lower for bigram in _PROJECT_INTENT_BIGRAMS)


def has_symbol_intent(query: str) -> bool:
    """Return True if the query contains CamelCase identifiers (e.g. TodoItem, IDateTime)."""
    return bool(re.search(r"[A-Z][a-z][A-Za-z0-9]*[A-Z]", query))


def should_overfetch(query: str) -> bool:
    """Return True when overfetching candidates would improve recall for this query."""
    return has_project_file_intent(query) or has_symbol_intent(query)


# Bounds for the overfetch candidate window. The 150 cap bounds rerank cost on
# normal n_results values; the n_results floor guarantees a caller asking for
# more than 150 results still receives the count it requested.
_OVERFETCH_MULTIPLIER = 15
_OVERFETCH_MIN = 50
_OVERFETCH_MAX = 150


def overfetch_limit(n_results: int) -> int:
    """
    Return the LanceDB ``limit()`` value for an intent query asking for n_results.

    Bounded to [n_results, max(_OVERFETCH_MAX, n_results)] so the candidate
    window never falls below what the caller requested.
    """
    bounded = min(max(n_results * _OVERFETCH_MULTIPLIER, _OVERFETCH_MIN), _OVERFETCH_MAX)
    return max(n_results, bounded)


def _score(
    row: Dict[str, Any],
    query_tokens: List[str],
    project_intent: bool,
    symbol_intent: bool,
) -> float:
    """Composite rank score (lower = better). Base is L2 distance; bonuses are subtracted."""
    distance = float(row.get("_distance", 0.0))
    bonus = 0.0

    source_file = str(row.get("source_file") or row.get("source") or "")
    stem = _source_stem(source_file)
    token_set = set(query_tokens)

    if project_intent:
        if any(source_file.lower().endswith(ext) for ext in _PROJECT_FILE_EXTS):
            bonus += _PROJECT_FILE_BONUS
            if stem in token_set:
                bonus += _SOURCE_STEM_MATCH_BONUS

    if symbol_intent:
        symbol_name = str(row.get("symbol_name") or "").lower()
        if stem in token_set:
            bonus += _SOURCE_STEM_MATCH_BONUS
        if symbol_name and symbol_name in token_set:
            bonus += _SYMBOL_MATCH_BONUS

    return distance - bonus


def rerank(
    candidates: List[Dict[str, Any]],
    query: str,
    n_results: int,
) -> List[Dict[str, Any]]:
    """
    Rerank a candidate list for a single query, returning at most n_results rows.

    Non-intent queries: return candidates[:n_results] in original vector order.
    Intent queries: sort by composite score (lower = better), tie-break by original rank.
    """
    if not candidates:
        return []

    is_project = has_project_file_intent(query)
    is_symbol = has_symbol_intent(query)

    if not is_project and not is_symbol:
        return candidates[:n_results]

    tokens = _query_tokens(query)

    scored = [
        (i, _score(row, tokens, is_project, is_symbol), row) for i, row in enumerate(candidates)
    ]
    # Primary sort by composite score; secondary by original vector rank for stability
    scored.sort(key=lambda x: (x[1], x[0]))

    return [row for _, _, row in scored[:n_results]]


def _looks_like_literal(term: str) -> bool:
    if '"' in term or term.endswith("?"):
        return False
    if any(c.isspace() for c in term):
        # A diagnostic label followed by a message, e.g. "parser: missing input".
        return bool(re.fullmatch(r"[\w.'-]+(?: [\w.'-]+)?: +\S.*", term))
    return (
        any(c in term for c in "_/\\:#@[]+%")
        or bool(re.search(r"\w[.-]\w", term))
        or any(c.isupper() for c in term[1:])
        or (any(c.isalpha() for c in term) and any(c.isdigit() for c in term))
    )


def literal_patterns(query: str) -> dict[str, str]:
    """Match the whole query in text, a symbol or a path suffix at a directory boundary."""
    term = query.strip()
    quoted = term.startswith('"') or term.endswith('"')
    if quoted:
        if len(term) < 2 or term[0] != term[-1]:
            return {}
        term = term[1:-1]
    if not (2 <= len(term) <= 256 and term.isprintable() and any(c.isalnum() for c in term)):
        return {}
    if not quoted and not _looks_like_literal(term):
        return {}
    escaped = re.escape(term)
    left = r"\b" if re.match(r"\w", term[0]) else ""
    right = r"\b" if re.match(r"\w", term[-1]) else ""
    path_start = "^" if term.startswith("/") else "(?:^|/)"
    return {
        "source_file": path_start + escaped + "$",
        "symbol_name": "^" + escaped + "$",
        "text": left + escaped + right,
    }


def _literal_match(row: dict, patterns: dict[str, str]) -> dict | None:
    for flags in (0, re.IGNORECASE):
        for field, pattern in patterns.items():
            value = row.get(field) or ""
            if match := re.search(pattern, value, flags):
                evidence: dict[str, Any] = {"field": field, "exact_case": not flags}
                text = row.get("text") or ""
                occurrence = match if field == "text" else re.search(patterns["text"], text, flags)
                if occurrence:
                    evidence["line_offset"] = text.count("\n", 0, occurrence.start())
                return evidence
    return None


def declaration_offset(row: dict) -> int | None:
    """Locate a declaration, ignoring references in comments and recursive calls."""
    name = row.get("symbol_name")
    language = row.get("language") or EXTENSION_LANG_MAP.get(
        os.path.splitext(row.get("source_file") or "")[1].lower()
    )
    if not name or not language:
        return None
    # Bound the work of the miner's language patterns on oversized stored lines.
    for offset, line in enumerate(row["text"][:16384].split("\n")):
        if name in line and extract_symbol(line[:512], language)[0] == name:
            return offset
    return None


class LiteralScan:
    """Observe one synchronous store query without changing the store's row format."""

    UNCHECKED = "not_checked"

    def __init__(self) -> None:
        self.checked = False

    @contextmanager
    def track(self) -> Iterator[None]:
        token = _current_scan.set(self)
        try:
            yield
        finally:
            _current_scan.reset(token)

    def evidence(self, hits: list[dict]) -> str:
        """Summarize only the hits left after filtering, deduplication and limits."""
        if any("literal_match" in (hit or {}) for hit in hits):
            return "match_returned"
        return "no_match_returned" if self.checked else self.UNCHECKED


_current_scan: ContextVar[LiteralScan | None] = ContextVar("literal_scan", default=None)


def promote_literals(
    candidates: list[dict], matches: list[dict], patterns: dict[str, str], limit: int
) -> list[dict]:
    """Prefer exact case, then file/symbol matches, then the original vector order."""
    scan = _current_scan.get()
    if scan is not None and patterns and matches:
        scan.checked = True
    ranked = []
    for row in matches:
        if evidence := _literal_match(row, patterns):
            symbol = evidence["field"] == "symbol_name"
            declaration = declaration_offset(row) if symbol else None
            if declaration is not None:
                evidence["line_offset"] = declaration
            ranked.append(
                {**row, "literal_match": evidence, "_declaration": declaration is not None}
            )
    ranked.sort(
        key=lambda r: (
            not r["literal_match"]["exact_case"],
            r["literal_match"]["field"] == "text",
            not r["_declaration"],
            "line_offset" not in r["literal_match"],
            # Languages without a recognized declaration still have source order.
            (r.get("line_start") or float("inf"))
            if r["literal_match"]["field"] == "symbol_name" and not r["_declaration"]
            else 0,
        )
    )

    # Keep space for semantic results and avoid flooding the prefix with one file.
    promoted = {}
    sources = set()
    for row in ranked:
        source = (row.get("wing"), row.get("source_file") or row["id"])
        if source in sources:
            continue
        sources.add(source)
        promoted[row["id"]] = row
        if len(promoted) == 2:
            break
    return [*promoted.values(), *(r for r in candidates if r["id"] not in promoted)][:limit]
