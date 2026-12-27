"""Deterministic, local credential filtering for new memory writes.

No originals, fingerprints, lookup service, or secret-resolution capability are retained.
Source locations are caller-supplied provenance, never inferred from credential text.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, cast
from urllib.parse import unquote, unquote_plus

from .errors import InvalidArgumentError

MAX_CREDENTIAL_CHARS = 16 * 1024 * 1024


class UnsafeCredentialError(InvalidArgumentError):
    def __init__(self) -> None:
        super().__init__(
            "Credential protection refused this write: a value or source identity cannot "
            "be isolated safely. Existing memory is unchanged; retry with secret-free input."
        )


_NAME = (
    r"(?:[\w.-]*?(?:password|passwd|pwd|passphrase|secret|token|api[_ -]?key|"
    r"private[_ -]?key|signing[_ -]?key|encryption[_ -]?key|access[_ -]?key)"
    r"(?:[_ -]?(?:value|id))?|(?:proxy-)?authorization|пароль|секрет|токен)"
)
_COMMENT = r"(?>/\*[\s\S]*?\*/)|//[^\r\n]*+"
_GAP = rf"(?:[ \t\r\n]|{_COMMENT})*+"
_APPEND = rf"(?P<append>{_GAP}\+={_GAP})"
_ASSIGN = re.compile(
    rf"(?i)(?<![\w.-])(?P<name>{_NAME})[\"'`]?"
    rf"(?:{_APPEND}|[ \t]*(?::|=(?!=)|\bis\b|\bэто\b)[ \t]*)"
)
_NAME_FULL = re.compile(rf"(?i){_NAME}\Z")
_AVAILABILITY_PROSE = re.compile(r"(?i)\x60?[ \t]+is[ \t]+available[ \t]+and[ \t]+\w")
_STRING_END_LINE = re.compile(r'\\n"[ \t]*(?=[\r\n]|\Z)')
_TOKEN = re.compile(
    r"(?<![\w])(?:sk-(?:ant-[\w-]+|proj-[\w-]+|[A-Za-z0-9_-]{20,})|"
    r"gh[pousr]_[A-Za-z0-9]{20,}|[g]ithub_pat_[A-Za-z0-9_]{20,}|"
    r"(?:AKIA|ASIA)[A-Z0-9]{16}|AIza[A-Za-z0-9_-]{35}|"
    r"xox[baprs]-[A-Za-z0-9-]{10,}|[rs]k_(?:live|test)_[A-Za-z0-9]{16,}|"
    r"npm_[A-Za-z0-9]{20,}|pypi-[A-Za-z0-9_-]{20,}|"
    r"glpat-[A-Za-z0-9_-]{20,}|hf_[A-Za-z0-9]{20,}|"
    r"xapp-[A-Za-z0-9-]{10,}|dop_v1_[a-f0-9]{64}|dapi[a-f0-9]{32}|"
    r"ya29\.[A-Za-z0-9_-]{20,}|AGE-SECRET-KEY-1[A-Z0-9]{58}|"
    r"SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{20,}|"
    r"eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)(?![\w])"
)
_AUTH = re.compile(
    rf"(?i)\b(?:authorization|proxy-authorization)[\"']?(?:{_APPEND}|[ \t]*[:=][ \t]*)"
)
_AUTH_PREFIX = re.compile(r"(?i)^(?:[ \t]*(Bearer|Basic|Token)[ \t]+|[ \t]+)")
_QUERY = re.compile(
    r"""(?:(?<![\w+.-])[a-zA-Z][a-zA-Z0-9+.-]*://|(?<!\S)/(?!/))[^\s?#"<>\x60]*\??|(?<!\S)\?"""
)
_QUERY_FIELD = re.compile(r"""[^&\s#"'<>\x60]*""")
_XML = re.compile(rf"(?i)<(?P<name>{_NAME})\s*>(?P<value>[^<]*)</(?P=name)\s*>")
_XML_SETTING = re.compile(rf"(?i)<[^<>]*\b(?:key|name)\s*=\s*[\"']{_NAME}[\"'][^<>]*>")
_PEM_START = re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----")
_MARKER = re.compile(
    r"\[secret:(?:password|token|secret|key|private_key|authorization)"
    r"(?: source=(?P<source>[A-Za-z0-9_./ -]+):\d+)?\]"
)
_URL = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^\s/@:?#]*:(?P<value>[^\s/@]*)@")
_EXTRA_USERINFO = re.compile(r"[^\s/?#@]*@")
_PATH = re.compile(r"[A-Za-z0-9_./ -]{1,500}\Z")
_PLACEHOLDER = re.compile(
    r"(?:\$\{[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\}|\$[A-Za-z_][\w]*|%[A-Za-z_][\w]*%|"
    r"\{\{[ \t]*\.?[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*[ \t]*\}\}|<[^\r\n<>]+>|"
    r"(?:vault|op|secret)://[^\s]+)\Z"
)
_LINE_BREAK = re.compile(r"\r\n|\r|\n")
_YAML_VALUE_END = re.compile(r"[\r\n]|[ \t]+#")
_VALUE_END = re.compile(r"[\s,;&\"'`}\]]")
_TEMPLATE = re.compile(r"(?:\$\{[^\r\n]+?\}|\{\{[^\r\n]+?\}\})")
_PARAMETER_PREFIX = re.compile(
    r"[ \t]*(?:export[ \t]+)?(?:async[ \t]+)?(?:function|def)[ \t]+\w+[ \t]*\("
    r"(?:[A-Za-z_]\w*[ \t]*:[ \t]*(?:string|str|number|int|float|boolean|bool)[ \t]*,[ \t]*)*\Z"
)
_STRUCTURAL_NUMBERS = frozenset(
    {
        "chunk_index",
        "line_start",
        "line_end",
        "line",
        "start_line",
        "end_line",
        "heading_level",
        "contains_mermaid",
        "contains_code",
        "contains_table",
        "compression_ratio",
        "original_tokens",
    }
)
_PARAMETER_TYPE = re.compile(r"(?:string|str|number|int|float|boolean|bool)[ \t]*(?=[,)=])")
_CODE_REFERENCE = re.compile(
    r"(?:os\.(?:getenv|environ\.get)\([ \t]*[\"'][A-Za-z_][\w]*[\"'][ \t]*\)|"
    r"os\.environ\[[\"'][A-Za-z_][\w]*[\"']\]|"
    r"(?:process\.env|settings|config|secrets|vault|var|local|data)\.[A-Za-z_]\w*|"
    r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\(\))"
)
_CODE_SUBSCRIPT_REFERENCE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\[[A-Za-z_]\w*\]")
_RUST_PATH = re.compile(r"(?:[A-Za-z_]\w*::)*Token::[A-Z]\w*\b(?=[ \t]*(?:$|[;,.(){}\]]|\n|=>))")
_RUST_FN = re.compile(
    r"[ \t]*(?:pub[ \t]+)?(?:async[ \t]+)?fn[ \t]+\w+[ \t]*\([ \t]*"
    r"(?:(?:&?self|\w+:[ \t]*&?\w+)[ \t]*,[ \t]*)*(?:mut[ \t]+)?\Z"
)
_RUST_INTEGER = r"[iu](?:size|8|16|32|64|128)"
_APPEND_OPERAND = re.compile(
    r"(?:&?[A-Za-z_]\w*(?:\.\w+)*(?:\(\)|\[(?:[A-Za-z_]\w*|[0-9]+)\])?|"
    rf"[0-9][0-9_]*(?:{_RUST_INTEGER})?)"
)
_APPEND_END = re.compile(
    # Consume whole comments. Punctuation inside them cannot end an assignment,
    # and the first code after them must still start a new statement.
    rf"(?:[ \t]|{_COMMENT}|(?<=[ \t])#[^\r\n]*+)*+(?:[;}}]|\Z|"
    rf"[\r\n](?:[ \t\r\n]|{_COMMENT}|#[^\r\n]*+)*+"
    r"(?:[;}]|\Z|(?!(?:or|and|as)\b)[^\W\d]))"
)
_ISOLATED_LITERAL = re.compile(r"[\w.+/~-]*={0,2}")
_RUST_NONE = re.compile(r"None(?:::[ \t]*<String>)?[ \t]*;")
_RUST_OPTION_TYPE = rf"Option[ \t]*<[ \t]*(?:{_RUST_INTEGER}|String|&str|Token)[ \t]*>"
_RUST_EMPTY_OPTION = re.compile(rf"token[ \t]*:[ \t]*{_RUST_OPTION_TYPE}[ \t]*=[ \t]*None[ \t]*;")
_RUST_PARAMETER = re.compile(
    rf"(?:&(?:str|Token)\b|{_RUST_INTEGER}|{_RUST_OPTION_TYPE})[ \t]*(?=[,)])"
)


def _matches(pattern: re.Pattern[str], text: str) -> Iterator[re.Match[str]]:
    # An append operator can span comments. Rescan them for their own assignments.
    pos = 0
    while match := pattern.search(text, pos):
        yield match
        pos = match.end() if match["append"] is None else match.start("append")


def _require_isolated_literal(payload: str) -> None:
    # One outer marker would conceal nested assignments from copy protection.
    if not (_ISOLATED_LITERAL.fullmatch(payload) or _MARKER.fullmatch(payload)):
        raise UnsafeCredentialError()


def _compound_reference(text: str, match: re.Match[str]) -> bool:
    operator = match["append"]
    if operator is None:
        return False
    start = match.end()
    if text[start : start + 1] in {"'", '"', "`"}:
        # The literal claims the scan up to its end, so a comment in the operator
        # must not hide an assignment of its own.
        gap = match.start("append")
        if _ASSIGN.search(text, gap, start) or _AUTH.search(text, gap, start):
            raise UnsafeCredentialError()
        left, right = _value_span(text, start)
        end = right + (left - start)
        if text[end : end + 1] not in " \t\r\n;" or not _APPEND_END.match(text, end):
            raise UnsafeCredentialError()
        payload = text[left:right]
        if match.re is _AUTH and (scheme := _AUTH_PREFIX.match(payload)):
            payload = payload[scheme.end() :]
        _require_isolated_literal(payload)
        return False
    # In shell syntax a compact unquoted append can be literal, even before a semicolon.
    operand = _APPEND_OPERAND.match(text, start)
    if operator == "+=" or not operand or not _APPEND_END.match(text, operand.end()):
        raise UnsafeCredentialError()
    return True


def _reference(value: str, *, literal: bool = True) -> bool:
    if _TOKEN.search(value) or _PEM_START.search(value):
        return False
    return bool(
        not value
        or _MARKER.fullmatch(value.strip("\r\n"))
        or _PLACEHOLDER.fullmatch(value)
        or (
            not literal
            and (
                _CODE_REFERENCE.fullmatch(value)
                or value in {"None", "null", "true", "false", "..."}
            )
        )
    )


def _kind(name: str) -> str:
    lowered = name.lower()
    if "authorization" in lowered:
        return "authorization"
    if "private" in lowered and "key" in lowered:
        return "private_key"
    if any(word in lowered for word in ("password", "passwd", "pwd", "passphrase", "пароль")):
        return "password"
    if "key" in lowered:
        return "key"
    return "token" if "token" in lowered or "токен" in lowered else "secret"


def _value_span(text: str, start: int, *, yaml_plain: bool = False) -> tuple[int, int]:
    marker = _MARKER.match(text, start)
    if marker:
        return start, marker.end()
    if start == len(text) or text[start] in "\r\n":
        return start, start
    if text[start] in "\"'`":
        quote = text[start]
        delimiter = quote * (3 if text.startswith(quote * 3, start) else 1)
        end = start + len(delimiter)
        while end < len(text):
            if text[end] == "\\":
                end += 2
            elif text.startswith(delimiter, end):
                return start + len(delimiter), end
            elif text[end] in "\r\n" and len(delimiter) == 1:
                raise UnsafeCredentialError()
            else:
                end += 1
        raise UnsafeCredentialError()
    reference = _TEMPLATE.match(text, start)
    if reference:
        return start, reference.end()
    if yaml_plain and text[start] not in "[{&*!|>":
        end = _YAML_VALUE_END.search(text, start)
        stop = end.start() if end else len(text)
        while stop > start and text[stop - 1] in " \t":
            stop -= 1
        return start, stop
    end = _VALUE_END.search(text, start)
    return start, end.start() if end else len(text)


def _line_tail(text: str, start: int) -> str:
    while start < len(text) and text[start] in " \t":
        start += 1
    if start == len(text) or text[start] in "\r\n":
        return ""
    return text[start : start + 8]


@dataclass
class _FieldEvidence:
    text: str
    structured: bool = False
    python_literals: dict[tuple[int, int], str] | None = None
    sources: set[tuple[str, str]] = field(default_factory=set)
    markers: set[tuple[int, int]] = field(default_factory=set)
    quoted_tokens: list[tuple[int, int, str]] = field(default_factory=list)
    scheme_labels: list[tuple[int, int]] = field(default_factory=list)
    authorization_payloads: dict[tuple[int, int], set[str]] = field(default_factory=dict)
    authorization_prefixes: dict[int, set[str]] = field(default_factory=dict)
    escaped_separators: set[str] = field(default_factory=set)
    embedded_values: set[str] = field(default_factory=set)

    def spellings(self, start: int, end: int, value: str) -> tuple[str, ...]:
        literal = self.text[start:end]
        decoded = _scalar_spellings(value, literal)
        if literal.startswith(("'", '"')) and ("\\" in literal or "''" in literal[1:-1]):
            if self.python_literals is None:
                self.python_literals = _python_mapping_literals(self.text)
            alternate = self.python_literals.get((start, end))
            if alternate:
                decoded += (alternate,)
        return decoded

    def authorization(
        self, start: int, end: int, decoded: tuple[str, ...]
    ) -> tuple[int, tuple[str, ...]]:
        raw = self.text[start:end]
        scheme = _AUTH_PREFIX.match(raw)
        payload = start + scheme.end() if scheme else start
        if not decoded:
            if scheme and scheme[1]:
                self.authorization_prefixes[payload] = {scheme[0].lstrip(" \t")}
            return payload, ()

        copies = {raw, self.text[payload:end]}
        payloads: set[str] = set()
        prefixes: set[str] = set()
        raw_copy_start = payload
        for index, value in enumerate(decoded):
            copies.add(value)
            match = _AUTH_PREFIX.match(value)
            if value != raw:
                payloads.add(value[match.end() :] if match else value)
            if not match:
                continue
            # The same separator may be literal in YAML and escaped in Python.
            # Retain the raw and decoded payloads on either interpretation.
            if raw.startswith(match[0]):
                boundary = start + match.end()
            else:
                offset = self.project(value, (start, end))
                scheme_start = offset(match.start(1)) if match[1] else start
                separator = offset(match.end(1)) if match[1] else start
                copies.add(self.text[separator:end].lstrip(" \t"))
                boundary = offset(match.end())
                if match[1]:
                    prefixes.add(self.text[start:boundary].lstrip(" \t"))
                    prefixes.add(self.text[scheme_start:boundary])
            if match[1]:
                prefixes.add(match[0].lstrip(" \t"))
            raw_copy_start = max(raw_copy_start, boundary)
            copies.update((value[match.end() :], self.text[boundary:end]))
            # Replace the primary scalar unless an entire marker follows the
            # decoded separator. Its original presentation and source must survive.
            if _MARKER.fullmatch(value, match.end()):
                if value != raw:
                    self.observe(value, (start, end))
                payload = boundary
            elif index == 0:
                payload = boundary
        if prefixes:
            self.authorization_prefixes[payload] = prefixes
        if payload != start:
            self.scheme_labels.append((start, payload))
        # A scheme belongs to an exact field, never to an embedded copy.
        # Compare payloads at the same position so the longest match wins.
        if raw_copy_start != start:
            payloads.add(self.text[raw_copy_start:end])
            self.authorization_payloads[payload, end] = payloads
            if self.text[raw_copy_start - 1].isalnum():
                escape = self.text.rindex("\\", start, raw_copy_start)
                self.escaped_separators.add(self.text[escape:raw_copy_start])
        return payload, tuple(copies)

    def observe_quoted_tokens(self) -> None:
        # A composed node can start at a tag or anchor, before an unrelated
        # comment. Only the scalar token owns the quoted contents.
        if '"' not in self.text or "\\" not in self.text:
            return
        import yaml
        from yaml.tokens import ScalarToken

        try:
            for token in yaml.scan(self.text, Loader=yaml.SafeLoader):
                if isinstance(token, ScalarToken) and token.style == '"':
                    start, end = token.start_mark.index + 1, token.end_mark.index - 1
                    if "\\" in self.text[start:end]:
                        self.quoted_tokens.append((start, end, token.value))
                        self.observe(token.value, (start, end))
        except yaml.YAMLError:
            # Ordinary code and prose need not form a YAML document.
            return

    def contextual_copies(
        self,
        matches: set[tuple[int, int]],
        aliases: set[str],
        bounded: re.Pattern[str],
        decoded: re.Pattern[str],
        copies: re.Pattern[str] | None,
    ) -> None:
        # Only the decoded scalar can establish both identifier boundaries.
        # Project the payload alone, preserving the spelling of its neighbors.
        cursor = 0
        for start, end, scalar in self.quoted_tokens:
            matches.update(m.span() for m in bounded.finditer(self.text, cursor, start))
            offset = self.project(scalar, (start, end))
            pos = 0
            while match := decoded.search(scalar, pos):
                pos = match.end()
                longer = copies.match(scalar, match.start()) if copies else None
                if longer and longer.end() > pos:
                    pos = longer.end()
                elif not bounded.match(scalar, match.start()):
                    if aliases:
                        left, right = offset(match.start()), offset(pos)
                        if self.text[left:right] in aliases:
                            matches.discard((left, right))
                    continue
                matches.add((offset(match.start()), offset(pos)))
            cursor = end
        matches.update(m.span() for m in bounded.finditer(self.text, cursor))

    def project(self, scalar: str, bounds: tuple[int, int] | None) -> Callable[[int], int]:
        """Map increasing decoded offsets back into one validated quoted token."""
        decoded_pos = 0
        raw_pos, end = bounds or (0, len(scalar))

        def offset(target: int) -> int:
            nonlocal decoded_pos, raw_pos
            if bounds is None:
                return target
            from yaml.scanner import Scanner

            while decoded_pos < target:
                if raw_pos >= end:
                    raise UnsafeCredentialError()
                if self.text[raw_pos] in " \t\r\n":
                    left = raw_pos
                    while raw_pos < end and self.text[raw_pos] in " \t\r\n":
                        raw_pos += 1
                    spaces = self.text[left:raw_pos]
                    # In a quoted YAML scalar a single break folds to a space.
                    # Additional breaks preserve blank lines, without indentation.
                    breaks = len(spaces.strip(" \t").splitlines())
                    if breaks:
                        spaces = " " if breaks == 1 else "\n" * (breaks - 1)
                    if not scalar.startswith(spaces, decoded_pos):
                        raise UnsafeCredentialError()
                    decoded_pos += len(spaces)
                    continue
                if self.text[raw_pos] == "\\":
                    code = self.text[raw_pos + 1]
                    if code not in Scanner.ESCAPE_CODES and code not in Scanner.ESCAPE_REPLACEMENTS:
                        raise UnsafeCredentialError()
                    raw_pos += 1 + Scanner.ESCAPE_CODES.get(code, 0)
                elif self.text[raw_pos] != scalar[decoded_pos]:
                    raise UnsafeCredentialError()
                raw_pos += 1
                decoded_pos += 1
            if decoded_pos != target:
                raise UnsafeCredentialError()
            return raw_pos

        return offset

    def observe(self, scalar: str, bounds: tuple[int, int] | None = None) -> None:
        if bounds is not None:
            # Directly visible markers are checked by the raw pass, even after
            # a fold. Only escaped presentations need coordinate projection.
            visible = [m[0] for m in _MARKER.finditer(self.text, *bounds)]
            if visible == [m[0] for m in _MARKER.finditer(scalar)]:
                return
        offset = self.project(scalar, bounds)
        for marker in _MARKER.finditer(scalar):
            start = offset(marker.start())
            if source := marker["source"]:
                spelling = self.text[offset(marker.start("source")) : offset(marker.end("source"))]
                self.sources.add((source, spelling))
            self.markers.add((start, offset(marker.end())))


def _structured_spans(
    text: str, equivalents: dict[tuple[int, int], tuple[str, ...]] | None, evidence: _FieldEvidence
) -> list[tuple[int, int, str]]:
    if not re.search(
        r"[\"']?(?:kind[\"']?\s*:\s*(?:(?:!!str|!<tag:yaml.org,2002:str>)\s+)?"
        r"[\"']?Secret\b|kty[\"']?\s*:)",
        text,
    ):
        return []
    import yaml
    from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

    spans: list[tuple[int, int, str]] = []
    visited: set[int] = set()

    def add_scalar(key: Node, value: Node, kind: str) -> None:
        start, end = value.start_mark.index, value.end_mark.index
        raw = text[start:end]
        if start < key.end_mark.index or raw.lstrip().startswith(("&", "*")):
            raise UnsafeCredentialError()
        # An unquoted typed marker parses as a YAML flow sequence.
        if _MARKER.fullmatch(raw):
            return
        if not isinstance(value, ScalarNode):
            raise UnsafeCredentialError()
        if _reference(value.value):
            return
        decoded = evidence.spellings(start, end, value.value)
        if raw.startswith(("'", '"')):
            start, end = start + 1, end - 1
        spans.append((start, end, kind))
        if equivalents is not None:
            equivalents[start, end] = decoded

    def walk(node: Node | None) -> None:
        if id(node) in visited:
            return
        visited.add(id(node))
        if isinstance(node, MappingNode):
            fields = {
                getattr(k, "value", None): v for k, v in node.value if isinstance(k, ScalarNode)
            }
            if getattr(fields.get("kty"), "value", None) in ("RSA", "EC", "OKP", "oct"):
                for key, value in node.value:
                    if getattr(key, "value", None) in {"d", "p", "q", "dp", "dq", "qi", "oth", "k"}:
                        add_scalar(key, value, "private_key")
            if any(
                getattr(key, "value", None) == "kind" and getattr(value, "value", None) == "Secret"
                for key, value in node.value
            ):
                for key, data in node.value:
                    if getattr(key, "value", None) not in ("data", "stringData"):
                        continue
                    if not isinstance(data, MappingNode):
                        raise UnsafeCredentialError()
                    for field, value in data.value:
                        add_scalar(field, value, "secret")
            for key, value in node.value:
                walk(key)
                walk(value)
        elif isinstance(node, SequenceNode):
            for value in node.value:
                walk(value)

    try:
        compose_all: Callable[..., Iterable[Node | None]] = vars(yaml)["compose_all"]
        for document in compose_all(text, Loader=yaml.SafeLoader):
            walk(document)
    except yaml.YAMLError:
        raise UnsafeCredentialError() from None
    evidence.structured = True
    return spans


def _scalar_spellings(value: str, literal: str) -> tuple[str, ...]:
    decoded = (value,)
    if re.search(r"[\ud800-\udfff]", value):
        # JSON joins escaped surrogate pairs. YAML retains the individual units.
        try:
            scalar = json.loads(literal)
            scalar.encode("utf-8")
        except ValueError:
            raise UnsafeCredentialError() from None
        decoded += (scalar,)
    return decoded


def _literal_spellings(literal: str) -> tuple[str, ...]:
    try:
        decoded = ast.parse(literal, mode="eval").body
    except (ValueError, SyntaxError):
        return ()
    if isinstance(decoded, ast.Constant) and isinstance(decoded.value, str) and decoded.value:
        return _scalar_spellings(decoded.value, literal)
    return ()


def _python_mapping_literals(text: str) -> dict[tuple[int, int], str]:
    """Index full string tokens once, before removing quotes or an auth scheme."""
    snippet = text.lstrip(" \t\r\n")
    try:
        tree = ast.parse(snippet)
    except (SyntaxError, ValueError):
        return {}
    except RecursionError:
        raise UnsafeCredentialError() from None

    encoded = snippet.encode()
    lines = [0, *(m.end() for m in re.finditer(rb"\r\n?|\n", encoded))]
    literals: dict[tuple[int, int], str] = {}
    # YAML block fields can parse as bare annotations, with no assigned value.
    statements = (
        stmt for stmt in tree.body if not (isinstance(stmt, ast.AnnAssign) and stmt.value is None)
    )
    for node in (child for stmt in statements for child in ast.walk(stmt)):
        if not isinstance(node, ast.Dict):
            continue
        for key, value in zip(node.keys, node.values, strict=True):
            if (
                isinstance(key, ast.Constant)
                and isinstance(key.value, str)
                and isinstance(value, ast.Constant)
                and isinstance(value.value, str)
                and value.value
                and value.end_lineno is not None
                and value.end_col_offset is not None
            ):
                start = lines[value.lineno - 1] + value.col_offset
                end = lines[value.end_lineno - 1] + value.end_col_offset
                literals[start, end] = value.value

    # AST columns count UTF-8 bytes. Map back to the original character offsets
    # in one pass, including the snippet's leading whitespace.
    offsets: dict[int, int] = {}
    previous = 0
    position = len(text) - len(snippet)
    for index in sorted({i for pair in literals for i in pair}):
        position += len(encoded[previous:index].decode())
        offsets[index] = position
        previous = index
    return {(offsets[a], offsets[b]): value for (a, b), value in literals.items()}


def _yaml_assignment_values(
    text: str, uri_bounds: dict[int, tuple[int, str | None]], evidence: _FieldEvidence
) -> dict[int, tuple[int, int, tuple[str, ...]]]:
    """Use parser marks for inline YAML/JSON scalars; never include sibling fields."""
    import yaml
    from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

    values: dict[int, tuple[int, int, tuple[str, ...]]] = {}
    visited: set[int] = set()

    def walk(node: Node | None) -> None:
        if id(node) in visited:
            return
        visited.add(id(node))
        if isinstance(node, ScalarNode) and ("://" in node.value or "?" in node.value):
            quote = int(node.style in {"'", '"'})
            uri_bounds[node.start_mark.index + quote] = (node.end_mark.index - quote, node.style)
        if isinstance(node, MappingNode):
            for key, value in node.value:
                if isinstance(key, ScalarNode) and _NAME_FULL.fullmatch(key.value):
                    start = key.start_mark.index
                    if text[start : start + 1] in {"'", '"'}:
                        start += 1
                    left, right = value.start_mark.index, value.end_mark.index
                    decoded = ()
                    if isinstance(value, ScalarNode):
                        decoded = evidence.spellings(left, right, value.value)
                    values[start] = (left, right, decoded)
                walk(value)
        elif isinstance(node, SequenceNode):
            for value in node.value:
                walk(value)

    try:
        compose_all: Callable[..., Iterable[Node | None]] = vars(yaml)["compose_all"]
        for document in compose_all(text, Loader=yaml.SafeLoader):
            walk(document)
    except yaml.YAMLError:
        uri_bounds.clear()
        return {}
    return values


def _valid_temporal(value: str, name: str) -> bool:
    if name not in {"valid_from", "valid_to", "extracted_at"}:
        return False
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            date.fromisoformat(value)
            return True
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)", value):
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            return True
    except ValueError:
        pass
    return False


def _decode_uri(raw: str, *, query: bool) -> str:
    try:
        return (unquote_plus if query else unquote)(raw, errors="strict")
    except UnicodeError:
        raise UnsafeCredentialError() from None


def _escaped_uri_values(raw: str) -> tuple[str, ...]:
    import yaml

    literal = '"' + raw + '"'
    try:
        value = yaml.safe_load(literal)
    except (yaml.YAMLError, ValueError):
        raise UnsafeCredentialError() from None
    # Decoding must not introduce a new field or change the URI component.
    if not isinstance(value, str) or re.findall(r"[\s/?#@&]", value) != re.findall(
        r"[\s/?#@&]", raw
    ):
        raise UnsafeCredentialError()
    return _scalar_spellings(value, literal)


def _query_spans(
    text: str,
    scan: str,
    spans: list[tuple[int, int, str]],
    remember_uri: Callable[[int, int, int, bool], None],
) -> set[int]:
    """Split on literal & before decoding. A semicolon belongs to the query value."""
    keys: set[int] = set()
    for query in _QUERY.finditer(scan):
        # Consume the entire prefix even without a query. Retrying each
        # embedded scheme against the same suffix would be quadratic.
        pos = query.end()
        if text[pos - 1] != "?":
            continue
        opening = text[query.start() - 1] if query.start() else ""
        ambiguous = False
        while True:
            field = _QUERY_FIELD.match(scan, pos)
            assert field is not None
            key, sep, raw = field.group().partition("=")
            end = field.end()
            name = unquote_plus(key)
            if sep and _NAME_FULL.fullmatch(name):
                if ambiguous:
                    raise UnsafeCredentialError()
                start = end - len(raw)
                stop = end
                marker = _MARKER.match(text, start)
                template = _TEMPLATE.match(text, start)
                if marker:
                    end = stop = marker.end()
                elif template:
                    end = stop = template.end()
                elif text.startswith("<", start):
                    close = text.find(">", start)
                    if close == -1 or not _PLACEHOLDER.fullmatch(text[start : close + 1]):
                        raise UnsafeCredentialError()
                    end = stop = close + 1
                elif not raw and start < len(text) and text[start] in "\"'\x60":
                    start, stop = _value_span(text, start)
                    end = stop + 1
                elif raw.endswith((",", ")", "]", "}")) or (
                    not raw and end < len(text) and text[end].isspace()
                ):
                    raise UnsafeCredentialError()
                if end < len(text) and text[end] not in "&# \t\r\n\"'\x60":
                    raise UnsafeCredentialError()
                if end < len(text) and text[end] in "\"'\x60":
                    if text[end] != opening or (
                        end + 1 < len(text) and text[end + 1] not in " \t\r\n,;)}]#"
                    ):
                        raise UnsafeCredentialError()
                keys.add(pos)
                value = text[start:stop]
                if not _reference(value):
                    spans.append((start, stop, _kind(name)))
                    remember_uri(query.start(), start, stop, True)
            elif end < len(text) and text[end] in "\"'\x60<>":
                # A quote can end an enclosing string. Never silently lose
                # a subsequent encoded credential key at this boundary.
                ambiguous = True
                while end < len(scan) and scan[end] not in "&#" and not scan[end].isspace():
                    end += 1
            if text[end : end + 1] != "&":
                break
            pos = end + 1
    return keys


def _spans(
    text: str,
    *,
    equivalents: dict[tuple[int, int], tuple[str, ...]] | None = None,
    evidence: _FieldEvidence | None = None,
) -> list[tuple[int, int, str]]:
    if len(text) > MAX_CREDENTIAL_CHARS:
        raise UnsafeCredentialError()
    if re.search(r"PuTTY-User-Key-File-\d+:", text):
        raise UnsafeCredentialError()
    evidence = evidence or _FieldEvidence(text)
    spans = _structured_spans(text, equivalents, evidence)
    for match in _PEM_START.finditer(text):
        end_label = match.group().replace("BEGIN", "END", 1)
        end = text.find(end_label, match.end())
        if end < 0:
            raise UnsafeCredentialError()
        spans.append((match.start(), end + len(end_label), "private_key"))
    uri_bounds: dict[int, tuple[int, str | None]] = {}
    yaml_values = None

    def assignments() -> dict[int, tuple[int, int, tuple[str, ...]]]:
        nonlocal yaml_values
        if yaml_values is None:
            yaml_values = _yaml_assignment_values(text, uri_bounds, evidence)
        return yaml_values

    def yaml_scalar(match: re.Match[str]) -> tuple[int, int, tuple[str, ...]] | None:
        parsed = assignments().get(match.start())
        if parsed is None:
            return None
        evidence.structured = True
        start, end, decoded = parsed
        if (
            start != match.end()
            or _LINE_BREAK.search(text, start, end)
            or text[start : start + 1] in {"&", "*", "!"}
        ):
            raise UnsafeCredentialError()
        if text[start : start + 1] in {"'", '"'}:
            start, end = start + 1, end - 1
        return start, end, decoded

    quoted_ends: dict[int, int] = {}

    def remember_uri(uri_start: int, start: int, end: int, query: bool) -> None:
        raw = text[start:end]
        opening = text[uri_start - 1] if uri_start else ""
        if opening in {"'", '"', "`"}:
            if uri_start not in quoted_ends:
                _, quoted_ends[uri_start] = _value_span(text, uri_start - 1)
            if end > quoted_ends[uri_start] or (query and end < len(text) and text[end].isspace()):
                raise UnsafeCredentialError()
        spellings = ()
        if "\\" in raw or "," in raw:
            # A URI match may run past a flow scalar into the next key. Only
            # the enclosing document can tell us where that scalar ends.
            assignments()
            bound = uri_bounds.get(uri_start)
            if bound is None or end > bound[0]:
                raise UnsafeCredentialError()
            if "\\" in raw:
                if bound[1] != '"':
                    raise UnsafeCredentialError()
                spellings = _escaped_uri_values(raw)
        if equivalents is not None:
            equivalents[start, end] = spellings + tuple(
                _decode_uri(item, query=query) for item in (raw, *spellings)
            )

    # Hide marker punctuation, whitespace and source labels from recognizers.
    # Equal lengths keep every span aligned with the original spelling.
    def opaque_marker(match: re.Match[str]) -> str:
        if _TOKEN.search(match[0]):
            raise UnsafeCredentialError()
        return "~" * len(match[0])

    scan = _MARKER.sub(opaque_marker, text)
    query_keys = _query_spans(text, scan, spans, remember_uri)
    authorities = []
    for match in _URL.finditer(scan):
        start, end = match.span("value")
        raw = text[start:end]
        if "?" in raw or "#" in raw:
            # An @ beyond a port and query/fragment delimiter isn't userinfo.
            if re.match(r"[0-9]+[?#]", raw):
                continue
            raise UnsafeCredentialError()
        if _EXTRA_USERINFO.match(scan, match.end()):
            raise UnsafeCredentialError()
        authorities.append(match.span())
        marker = _MARKER.match(text, start)
        if marker and marker.end() != end:
            raise UnsafeCredentialError()
        if not _reference(raw):
            spans.append((start, end, "password"))
            remember_uri(match.start(), start, end, False)

    evidence.observe_quoted_tokens()

    # Neither userinfo nor marker provenance introduces a header.
    ranges = iter(sorted([*authorities, *evidence.markers]))
    excluded = next(ranges, None)
    marker_end = 0
    for match in _matches(_AUTH, scan):
        if match.start() < marker_end:
            continue
        while excluded is not None and excluded[1] <= match.start():
            excluded = next(ranges, None)
        if match.start() in query_keys or (excluded is not None and excluded[0] <= match.start()):
            continue
        start = match.end()
        if _compound_reference(text, match) or start == len(text):
            continue
        quoted = text[start] in "\"'`"
        parsed = yaml_scalar(match) if ":" in match.group() else None
        decoded = ()
        if parsed is not None:
            start, end, decoded = parsed
        elif quoted:
            start, end = _value_span(text, start)
            if "\\" in text[start:end] and text[match.end()] in {"'", '"'}:
                width = start - match.end()
                decoded = _literal_spellings(text[match.end() : end + width])
                if not decoded:
                    raise UnsafeCredentialError()
                evidence.observe(decoded[0], (start, end))
            if _line_tail(text, end + 1).startswith(("'", '"', "`", "+")):
                raise UnsafeCredentialError()
        else:
            newline = _LINE_BREAK.search(text, start)
            end = newline.start() if newline else len(text)
        payload, decoded = evidence.authorization(start, end, decoded)
        if payload != start:
            start = payload
            if not quoted:
                _, token_end = _value_span(text, start)
                rest = _line_tail(text, token_end)
                if rest and not rest.startswith(("#", "//", ";", ",", "}", "]", ")")):
                    raise UnsafeCredentialError()
                if parsed is None:
                    end = token_end
        if (start, end) in evidence.markers:
            marker_end = end
            continue
        if not _reference(text[start:end]):
            spans.append((start, end, "authorization"))
            if decoded and equivalents is not None:
                equivalents[start, end] = decoded
    for match in _XML.finditer(text):
        if not _reference(match["value"]):
            spans.append((*match.span("value"), _kind(match["name"])))
    for match in _XML_SETTING.finditer(text):
        value = re.search(r"\bvalue\s*=\s*([\"'])(.*?)\1", match.group(), re.IGNORECASE)
        if value and not _reference(value[2]):
            spans.append((match.start() + value.start(2), match.start() + value.end(2), "secret"))
    spans.extend((*match.span(), "token") for match in _TOKEN.finditer(scan))
    evidence.observe(text)
    covered = iter(sorted([*evidence.markers, *((a, b) for a, b, _ in spans)]))
    interval = next(covered, None)
    assignment_end = 0
    for match in _matches(_ASSIGN, text):
        while interval is not None and interval[1] <= match.start():
            interval = next(covered, None)
        if match.start() < assignment_end or (
            interval is not None and interval[0] <= match.start()
        ):
            continue
        if match.start() in query_keys or match["name"].lower() in {
            "authorization",
            "proxy-authorization",
        }:
            continue
        if _compound_reference(text, match):
            continue
        value_start = match.end()
        if match["name"].lower().endswith("token") and _AVAILABILITY_PROSE.match(
            text, match.end("name")
        ):
            continue
        if match["name"] == "Token" and _RUST_PATH.match(text, match.start()):
            continue
        line_start = max(text.rfind("\n", 0, match.start()), text.rfind("\r", 0, match.start())) + 1
        if match["name"] == "token":
            prefix = text[line_start : match.start()]
            if (
                match.group().rstrip().endswith(":")
                and _RUST_PARAMETER.match(text, value_start)
                and _RUST_FN.fullmatch(prefix, prefix.rfind("}") + 1)
            ):
                continue
            if re.search(r"(?:^|[;{}])[ \t]*let[ \t]+(?:mut[ \t]+)?\Z", prefix):
                if _RUST_EMPTY_OPTION.match(text, match.start()):
                    continue
                if match.group().rstrip().endswith("="):
                    path = _RUST_PATH.match(text, value_start)
                    if path and _line_tail(text, path.end()).startswith(";"):
                        continue
                    if _RUST_NONE.match(text, value_start):
                        continue
        annotation = _PARAMETER_TYPE.match(text, value_start)
        if annotation:
            if _PARAMETER_PREFIX.fullmatch(text, line_start, match.start()):
                value_start = annotation.end()
                if text[value_start] != "=":
                    continue
                value_start += 1
                while value_start < len(text) and text[value_start] in " \t":
                    value_start += 1
        yaml_plain = bool(
            ":" in text[match.start("name") + len(match["name"]) : match.end()]
            and re.fullmatch(r"[ \t]*(?:-[ \t]+)?[\"']?", text[line_start : match.start()])
        )
        flow = ":" in match.group() and text[line_start : match.start()].rstrip(" \t\"'").endswith(
            ("{", ",")
        )
        parsed = yaml_scalar(match) if yaml_plain or flow else None
        reference = _CODE_REFERENCE.match(text, value_start)
        if not reference and "=" in text[match.end("name") : value_start]:
            reference = _CODE_SUBSCRIPT_REFERENCE.match(text, value_start)
        if reference:
            if parsed is not None and parsed[1] != reference.end():
                raise UnsafeCredentialError()
            if yaml_plain and parsed is None:
                _, scalar_end = _value_span(text, value_start, yaml_plain=True)
                if scalar_end != reference.end():
                    raise UnsafeCredentialError()
            rest = _line_tail(text, reference.end())
            if rest.startswith(";") and ":" in match.group():
                raise UnsafeCredentialError()
            if rest and not rest.startswith(("#", "//", ";", ",", "}", "]", ")")):
                raise UnsafeCredentialError()
            continue
        quoted = text[value_start : value_start + 1] in {"'", '"', "`"}
        decoded = ()
        if parsed is not None:
            start, end, decoded = parsed
            if start == end:
                continue
        else:
            start, end = _value_span(text, value_start, yaml_plain=yaml_plain)
            if flow and not quoted and _line_tail(text, end).startswith(";"):
                raise UnsafeCredentialError()
        if yaml_plain and parsed is None and not quoted:
            if text[value_start : value_start + 1] == "#":
                raise UnsafeCredentialError()
            newline = _LINE_BREAK.search(text, end)
            indent = len(text[line_start:]) - len(text[line_start:].lstrip(" \t"))
            if newline:
                for following in text[newline.end() :].splitlines():
                    stripped = following.lstrip(" \t")
                    if not stripped or stripped.startswith("#"):
                        continue
                    if len(following) - len(stripped) > indent:
                        raise UnsafeCredentialError()
                    break
        # A final key=value inside a double-quoted line can end in a literal
        # newline escape. Keep the escape outside the value and its copies.
        if (
            not quoted
            and match["append"] is None
            and match.group().rstrip().endswith("=")
            and re.fullmatch(r'[ \t]*"[^"\r\n]*', text[line_start : match.start()])
        ):
            if _MARKER.fullmatch(text, start, end) and _STRING_END_LINE.match(text, end):
                continue
            if (
                end > start + 2
                and _STRING_END_LINE.match(text, end - 2)
                and re.fullmatch(r"[A-Za-z0-9_-]+", text[start : end - 2])
            ):
                spans.append((start, end - 2, _kind(match["name"])))
                evidence.embedded_values.add(text[start : end - 2])
                assignment_end = end
                continue
        value = text[start:end]
        if not value and start < len(text):
            following = text[start:].lstrip("\r\n")
            if following and not re.match(r"[A-Za-z_][\w-]*[ \t]*:", following):
                raise UnsafeCredentialError()
        # References in code are not credentials. Expressions that mix a literal
        # with computation cannot safely be reduced to one credential value.
        delimiter_size = 0
        if quoted:
            quote = text[value_start]
            delimiter_size = 3 if text.startswith(quote * 3, value_start) else 1
        rest = _line_tail(text, end + delimiter_size)
        if (
            rest.startswith(("+", "|", "\\", "*", '"', "'", "`"))
            or re.match(r"(?:or|and|if|else)\b|[?:/%^-]", rest)
            or re.match(r"\.[A-Za-z_]", rest)
            or (not quoted and re.fullmatch(r"[|>][+-]?\d?", value))
        ):
            raise UnsafeCredentialError()
        if not quoted and rest.startswith(";"):
            if match.start() and text[match.start() - 1] in "?&":
                raise UnsafeCredentialError()
            if not re.match(r"[ \t]*;[ \t]*(?:$|[\r\n#}]|[\w. -]+=)", text[end:]):
                raise UnsafeCredentialError()
        if _reference(value, literal=quoted) or (decoded and _MARKER.fullmatch(decoded[0])):
            if (
                not quoted
                and rest
                and not rest.startswith(("#", "//", ";", ",", "}", "]", ")", "&"))
            ):
                raise UnsafeCredentialError()
            if yaml_plain and rest.startswith(";"):
                raise UnsafeCredentialError()
            continue
        if not quoted and rest.startswith((",", "&")):
            if not re.match(r",[ \t]*(?:[\"']?[\w.-]+[\"']?[ \t]*[:=]|[}\]])", text[end:]):
                raise UnsafeCredentialError()
        if not quoted and rest and not rest.startswith(("#", "//", ";", ",", "}", "]", ")")):
            raise UnsafeCredentialError()
        if not quoted and not _TEMPLATE.fullmatch(value) and any(char in value for char in "([{\\"):
            raise UnsafeCredentialError()
        kind = _kind(match["name"])
        if kind == "authorization":
            _require_isolated_literal(value)
        assignment_end = end
        # An unquoted YAML scalar can also be a typed default. Only a literal
        # default needs both spans for copy protection.
        if yaml_plain and not quoted and annotation and text[annotation.end()] == "=":
            default = text[annotation.end() + 1 : end].lstrip(" \t")
            if default.startswith(('"', "'")):
                left, right = _value_span(default, 0)
                if left < right and right + left == len(default):
                    inner = default[left:right]
                    offset = end - len(default) + left
                    if _reference(inner):
                        # Inspect the contents without treating a reference
                        # scheme or closing delimiter as part of an assignment.
                        if inner.startswith("<"):
                            body, prefix = inner[1:-1], 1
                        elif "://" in inner:
                            prefix = inner.index(":") + 1
                            body = inner[prefix:]
                        else:
                            continue
                        nested = _spans(body)
                        # The outer scan can also have found a literal inside
                        # the scalar, e.g. a URL password requiring the scheme.
                        if not nested and (interval is None or interval[0] >= end):
                            continue
                        base = offset + prefix
                        spans.extend((base + a, base + b, k) for a, b, k in nested)
                    spans.append((offset, offset + len(inner), kind))
        if decoded and equivalents is not None:
            equivalents[start, end] = decoded
        spans.append((start, end, kind))
    return spans


def _marker(kind: str, source: str | None, line: int) -> str:
    location = f" source={source}:{line}" if source else ""
    return f"[secret:{kind}{location}]"


def _replace(
    text: str, spans: Iterable[tuple[int, int, str]], source: str | None = None, line: int = 1
) -> str:
    # Prefer a containing span (e.g. a quoted password containing a provider token).
    merged: list[tuple[int, int, str]] = []
    for start, end, kind in sorted(spans, key=lambda s: (s[0], -s[1])):
        if merged and start < merged[-1][1]:
            previous = merged[-1]
            merged[-1] = (previous[0], max(end, previous[1]), previous[2])
        else:
            merged.append((start, end, kind))
    parts: list[str] = []
    previous_end = 0
    number = line
    for start, end, kind in merged:
        unchanged = text[previous_end:start]
        number += sum(1 for _ in _LINE_BREAK.finditer(unchanged))
        breaks = "".join(m.group() for m in _LINE_BREAK.finditer(text, start, end))
        parts.extend((unchanged, _marker(kind, source, number), breaks))
        number += sum(1 for _ in _LINE_BREAK.finditer(breaks))
        previous_end = end
    parts.append(text[previous_end:])
    return "".join(parts)


def _check_yaml_copies(original: str, rendered: str, structured: bool) -> None:
    # A copy marker can also start a sequence at the start of a block scalar.
    if not structured and "{" not in original and "[" not in original:
        return
    import yaml
    from yaml.events import CollectionStartEvent

    def has_flow(text: str) -> bool:
        found = False
        for event in yaml.parse(text, Loader=yaml.SafeLoader):
            if isinstance(event, CollectionStartEvent) and event.flow_style:
                found = True
        return found

    try:
        has_flow(rendered)
    except yaml.YAMLError:
        try:
            if structured or has_flow(original):
                raise UnsafeCredentialError() from None
        except yaml.YAMLError:
            return


def protect_text(text: str, *, source_file: str | None = None, line_start: int = 1) -> str:
    """Keep unaffected text and line endings verbatim; replace credential values."""
    return protect_record(
        {"text": text, "source_file": source_file, "line_start": line_start},
        identities=("source_file",),
    )["text"]


def require_safe_identity(*values: str | None) -> None:
    """Reject unsafe identities rather than rename them and collide with other records."""
    for value in values:
        if isinstance(value, str):
            protect_record({"id": value}, identities=("id",))


def protect_record(record: dict[str, Any], *, identities: tuple[str, ...] = ()) -> dict[str, Any]:
    """Filter text and metadata, including copies within this record.

    Call before validation, deduplication, derived IDs, previews, or embeddings.
    Identity changes reject the entire record. Nested metadata uses the same policy.
    """
    originals: set[str] = set()
    embedded_values: set[str] = set()
    exact_fields: set[str] = set()
    auth_contexts: dict[str, set[str]] = {}
    auth_aliases: set[str] = set()
    escaped_separators: set[str] = set()
    incoming_sources: set[tuple[str, str]] = set()
    field_evidence: dict[str, _FieldEvidence] = {}
    span_cache: dict[str, list[tuple[int, int, str]]] = {}

    def spans_for(value: str) -> list[tuple[int, int, str]]:
        if value not in span_cache:
            span_cache[value] = _spans(value)
        return span_cache[value]

    def field_context(mapping: Mapping[Any, Any], key: Any, parent: str) -> str:
        if parent == "_kubernetes_data":
            return "secret"
        if mapping.get("kind") == "Secret" and key in {"data", "stringData"}:
            if not isinstance(mapping[key], Mapping) or any(
                not isinstance(v, str) for v in mapping[key].values()
            ):
                raise UnsafeCredentialError()
            return "_kubernetes_data"
        if mapping.get("kty") in ("RSA", "EC", "OKP", "oct") and key in {
            "d",
            "p",
            "q",
            "dp",
            "dq",
            "qi",
            "oth",
            "k",
        }:
            return "private_key"
        if key == "object" and "predicate" in mapping:
            predicate = str(mapping["predicate"]).strip().lower().replace(" ", "_")
            if _NAME_FULL.fullmatch(predicate):
                return predicate
            if re.search(rf"(?i)\b{_NAME}$", str(mapping.get("subject", ""))):
                return "secret"
        return str(key)

    def collect(value: Any, name: str = "") -> None:
        if isinstance(value, str):
            if _NAME_FULL.fullmatch(name) and not _reference(value):
                originals.add(value)
            if value in span_cache:
                return
            equivalents: dict[tuple[int, int], tuple[str, ...]] = {}
            evidence = _FieldEvidence(value)
            span_cache[value] = _spans(value, equivalents=equivalents, evidence=evidence)
            embedded_values.update(evidence.embedded_values)
            incoming_sources.update(evidence.sources)
            if (
                evidence.structured
                or evidence.markers
                or evidence.scheme_labels
                or evidence.quoted_tokens
            ):
                field_evidence[value] = evidence
            for start, end, _ in span_cache[value]:
                raw = value[start:end]
                if raw:
                    payloads = evidence.authorization_payloads.get((start, end))
                    if prefixes := evidence.authorization_prefixes.get(start):
                        simple = {
                            item
                            for item in payloads or (raw,)
                            if item.isalpha() or item.isdecimal()
                        }
                        for item in simple:
                            auth_contexts.setdefault(item, set()).update(prefixes)
                        if payloads and simple:
                            # Separate raw aliases until all independent literals are known.
                            auth_aliases.update(payloads - simple)
                            payloads = simple
                    if payloads:
                        exact_fields.update(item for item in equivalents[start, end] if item)
                        originals.update(item for item in payloads if item)
                        escaped_separators.update(evidence.escaped_separators)
                        continue
                    originals.add(raw)
                    if (start, end) in equivalents:
                        originals.update(item for item in equivalents[start, end] if item)
                        continue
                    # With no escapes, Python literal concatenation can only invent copies.
                    if "\\" not in raw:
                        continue
                    for delimiter in ('"""', "'''", "'"):
                        if value.endswith(delimiter, 0, start) and value.startswith(delimiter, end):
                            break
                    else:
                        delimiter = '"'
                    originals.update(_literal_spellings(delimiter + raw + delimiter))
        elif isinstance(value, Mapping):
            mapping = cast("Mapping[Any, Any]", value)
            for key, item in mapping.items():
                collect(key)
                collect(item, field_context(mapping, key, name))
        elif isinstance(value, (list, tuple)):
            for item in cast("Iterable[Any]", value):
                collect(item, name)
        elif (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and _NAME_FULL.fullmatch(name)
        ):
            originals.add(str(value))

    collect(record)
    auth_aliases.difference_update(originals)
    originals.update(auth_aliases)

    def copy_pattern(values: Iterable[str]) -> re.Pattern[str] | None:
        copies = sorted(values, key=lambda v: (-len(v), v))
        # An escaped horizontal separator can end with a word character.
        left = r"(?<![^\W_])" + "".join(f"|(?<={re.escape(s)})" for s in escaped_separators)
        return (
            re.compile(f"(?:{left})(?:" + "|".join(map(re.escape, copies)) + r")(?![^\W_])")
            if copies
            else None
        )

    metadata_copies = copy_pattern(originals)
    text_copies = copy_pattern(
        value for value in originals if not value.isalpha() and not value.isdecimal()
    )

    bounded: list[str] = []
    decoded: list[str] = []
    for value in sorted(auth_contexts, key=len, reverse=True):
        for prefix in sorted(auth_contexts[value]):
            scheme, payload = re.escape(prefix), re.escape(value)
            bounded.append(rf"(?<=(?<!\w){scheme}){payload}(?!\w)")
            # A decoded token must contain a literal scheme separator.
            if _AUTH_PREFIX.fullmatch(prefix):
                decoded.append(rf"(?<={scheme}){payload}")
    bounded_contexts = re.compile("|".join(bounded)) if bounded else None
    decoded_contexts = re.compile("|".join(decoded)) if decoded else None

    # Whole headers still count for exact fields, identities and marker paths.
    originals.update(exact_fields)
    source_cache: dict[str | None, str | None] = {}

    def safe_source(value: Any) -> str | None:
        if not isinstance(value, str):
            return None
        if value in source_cache:
            return source_cache[value]
        candidate = value if value and _PATH.fullmatch(value) and not spans_for(value) else None
        if candidate and any(original in candidate for original in originals):
            candidate = None
        source_cache[value] = candidate
        return candidate

    # Check only the path, after gathering all raw and decoded originals.
    # The marker kind and line number are structural, even when they coincide.
    if any(
        safe_source(path) is None or (raw != path and any(value in raw for value in originals))
        for path, raw in incoming_sources
    ):
        raise UnsafeCredentialError()

    line = record.get("line_start", 1)
    reliable_line = type(line) is int and line > 0
    source = safe_source(record.get("source_file")) if reliable_line else None
    line = line if reliable_line else 1

    # Copies have no physical line of their own. Only a unique line in the
    # supplied source text can establish an address for an exact copy.
    copy_lines: dict[str, int | None] = {}
    text = record.get("text")
    if source and isinstance(text, str):
        previous, number = 0, line
        for start, end, _ in sorted(spans_for(text)):
            number += sum(1 for _ in _LINE_BREAK.finditer(text, previous, start))
            previous = start
            raw = text[start:end]
            copy_lines[raw] = number if copy_lines.get(raw, number) == number else None

    def clean(
        value: Any,
        name: str = "",
        source: str | None = source,
        line: int = line,
        *,
        field_name: bool = False,
    ) -> Any:
        if isinstance(value, str):
            spans = list(spans_for(value))
            if name not in {"text", "document", "content"}:
                location = copy_lines.get(value)
                if location is None or source != record.get("source_file"):
                    source = None
                else:
                    line = location
            if not spans and _valid_temporal(value, name):
                return value
            if _NAME_FULL.fullmatch(name) and not _reference(value):
                return _replace(value, [(0, len(value), _kind(name))], source, line)
            if not field_name and value in originals and not _reference(value):
                return _replace(value, [*spans, (0, len(value), "secret")], source, line)
            evidence = field_evidence.get(value)
            in_text = name in {"text", "content", "document"}
            copies = text_copies if in_text else metadata_copies
            if not field_name and (copies or (in_text and (bounded_contexts or embedded_values))):
                matches = (m.span() for m in copies.finditer(value)) if copies else ()
                if in_text and embedded_values:
                    combined = set(matches)
                    for copy in re.finditer(r"""(["'`])([A-Za-z0-9_-]+)(?=(?:\\n)?\1)""", value):
                        if copy[2] in embedded_values:
                            combined.add(copy.span(2))
                    matches = sorted(combined)
                if in_text and bounded_contexts and decoded_contexts:
                    field = evidence or _FieldEvidence(value)
                    combined = set(matches)
                    field.contextual_copies(
                        combined, auth_aliases, bounded_contexts, decoded_contexts, copies
                    )
                    matches = sorted(combined)
                labels = [m.span("name") for m in _matches(_ASSIGN, value) if m["append"] is None]
                if evidence:
                    labels.extend(evidence.markers)
                    labels.extend(evidence.scheme_labels)
                label_spans = iter(sorted(labels))
                label = next(label_spans, None)
                for start, end in matches:
                    while label is not None and label[1] <= start:
                        label = next(label_spans, None)
                    if label is None or label[0] > start:
                        spans.append((start, end, "secret"))
            rendered = _replace(value, spans, source, line)
            if len(spans) > len(spans_for(value)):
                _check_yaml_copies(value, rendered, bool(evidence and evidence.structured))
            return rendered
        if isinstance(value, Mapping):
            value = cast("Mapping[Any, Any]", value)
            if "source_file" in value:
                candidate_line = value.get("line_start")
                if type(candidate_line) is int and candidate_line > 0:
                    source, line = safe_source(value["source_file"]), candidate_line
                else:
                    source, line = None, 1
            return {
                clean(k, source=source, line=line, field_name=True): clean(
                    v, field_context(value, k, name), source, line
                )
                for k, v in value.items()
            }
        if isinstance(value, (list, tuple)):
            return [clean(v, name, source, line) for v in cast("Iterable[Any]", value)]
        if (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and (
                _NAME_FULL.fullmatch(name)
                or (not field_name and name not in _STRUCTURAL_NUMBERS and str(value) in originals)
            )
        ):
            return _marker(_kind(name), source, line)
        return value

    cleaned = clean(record)
    if any(cleaned.get(key) != record.get(key) for key in identities):
        raise UnsafeCredentialError()
    return cleaned


def protect_drawers(
    ids: Iterable[str],
    documents: Iterable[str],
    metadatas: Iterable[dict[str, Any]],
) -> tuple[list[str], list[str], list[dict[str, Any]]]:
    ids, documents, metadatas = list(ids), list(documents), list(metadatas)
    if not len(ids) == len(documents) == len(metadatas):
        raise ValueError("ids, documents, and metadatas must have equal lengths")
    rows = protect_records(
        [{**meta, "id": id_, "text": text} for id_, text, meta in zip(ids, documents, metadatas)],
        identities=("id", "source_file", "wing", "room"),
    )
    return (
        [r["id"] for r in rows],
        [r["text"] for r in rows],
        [{k: v for k, v in r.items() if k not in {"id", "text"}} for r in rows],
    )


def protect_fact(record: dict[str, Any]) -> dict[str, Any]:
    return protect_record(record, identities=("id", "source_file", "source_closet"))


def protect_records(
    records: list[dict[str, Any]], *, identities: tuple[str, ...] = ()
) -> list[dict[str, Any]]:
    """Apply the policy across a batch before any row can be written."""
    return [protect_record(row, identities=identities) for row in records]
