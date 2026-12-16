"""Deterministic, local credential filtering for new memory writes.

No originals, fingerprints, lookup service, or secret-resolution capability are retained.
Source locations are caller-supplied provenance, never inferred from credential text.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime
from typing import Any, cast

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
_ASSIGN = re.compile(
    rf"(?i)(?<![\w.-])(?P<name>{_NAME})[\"'`]?[ \t]*(?::|=(?!=)|\bis\b|\bэто\b)[ \t]*"
)
_NAME_FULL = re.compile(rf"(?i){_NAME}\Z")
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
_AUTH = re.compile(r"(?i)\b(?:authorization|proxy-authorization)[\"']?[ \t]*[:=][ \t]*")
_URL = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^\s/@:]*:(?P<value>[^\s/@]+)@")
_XML = re.compile(rf"(?i)<(?P<name>{_NAME})\s*>(?P<value>[^<]*)</(?P=name)\s*>")
_XML_SETTING = re.compile(rf"(?i)<[^<>]*\b(?:key|name)\s*=\s*[\"']{_NAME}[\"'][^<>]*>")
_PEM_START = re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----")
_MARKER = re.compile(
    r"\[secret:(?:password|token|secret|key|private_key|authorization)"
    r"(?: source=[A-Za-z0-9_./ -]+:\d+)?\]"
)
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


def _structured_spans(text: str) -> list[tuple[int, int, str]]:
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
                        if not isinstance(value, ScalarNode):
                            raise UnsafeCredentialError()
                        if not _reference(value.value):
                            start, end = value.start_mark.index, value.end_mark.index
                            if start < key.end_mark.index or text[start : start + 1] in {"&", "*"}:
                                raise UnsafeCredentialError()
                            if text[start : start + 1] in {"'", '"'}:
                                start, end = start + 1, end - 1
                            spans.append((start, end, "private_key"))
            if any(
                getattr(key, "value", None) == "kind" and getattr(value, "value", None) == "Secret"
                for key, value in node.value
            ):
                for key, data in node.value:
                    if getattr(key, "value", None) not in ("data", "stringData"):
                        continue
                    if not isinstance(data, MappingNode):
                        raise UnsafeCredentialError()
                    for _, value in data.value:
                        raw = text[value.start_mark.index : value.end_mark.index]
                        if raw.lstrip().startswith(("&", "*")):
                            raise UnsafeCredentialError()
                        if _MARKER.fullmatch(raw):
                            continue
                        if not isinstance(value, ScalarNode):
                            raise UnsafeCredentialError()
                        if _reference(value.value):
                            continue
                        # Alias values refer to a different source location. Refuse rather
                        # than leave the alias or an indirectly copied original behind.
                        if value.start_mark.index < data.start_mark.index:
                            raise UnsafeCredentialError()
                        start, end = value.start_mark.index, value.end_mark.index
                        if raw[:1] in {"'", '"'}:
                            start += 1
                            end -= 1
                        spans.append((start, end, "secret"))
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
    return spans


def _yaml_assignment_values(text: str) -> dict[int, tuple[int, int]]:
    """Use parser marks for inline YAML/JSON scalars; never include sibling fields."""
    import yaml
    from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

    values: dict[int, tuple[int, int]] = {}
    visited: set[int] = set()

    def walk(node: Node | None) -> None:
        if id(node) in visited:
            return
        visited.add(id(node))
        if isinstance(node, MappingNode):
            for key, value in node.value:
                if isinstance(key, ScalarNode) and _NAME_FULL.fullmatch(key.value):
                    start = key.start_mark.index
                    if text[start : start + 1] in {"'", '"'}:
                        start += 1
                    values[start] = (value.start_mark.index, value.end_mark.index)
                walk(value)
        elif isinstance(node, SequenceNode):
            for value in node.value:
                walk(value)

    try:
        compose_all: Callable[..., Iterable[Node | None]] = vars(yaml)["compose_all"]
        for document in compose_all(text, Loader=yaml.SafeLoader):
            walk(document)
    except yaml.YAMLError:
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


def _spans(text: str) -> list[tuple[int, int, str]]:
    if len(text) > MAX_CREDENTIAL_CHARS:
        raise UnsafeCredentialError()
    if re.search(r"PuTTY-User-Key-File-\d+:", text):
        raise UnsafeCredentialError()
    spans = _structured_spans(text)
    for match in _PEM_START.finditer(text):
        end_label = match.group().replace("BEGIN", "END", 1)
        end = text.find(end_label, match.end())
        if end < 0:
            raise UnsafeCredentialError()
        spans.append((match.start(), end + len(end_label), "private_key"))
    for match in _AUTH.finditer(text):
        start = match.end()
        if start == len(text):
            continue
        quoted = text[start] in "\"'`"
        if quoted:
            start, end = _value_span(text, start)
        else:
            newline = _LINE_BREAK.search(text, start)
            end = newline.start() if newline else len(text)
        scheme = re.match(r"(?i)(?:Bearer|Basic|Token)[ \t]+", text[start:end])
        if scheme:
            start += scheme.end()
            if not quoted:
                _, end = _value_span(text, start)
                rest = _line_tail(text, end)
                if rest and not rest.startswith(("#", "//", ";", ",", "}", "]", ")")):
                    raise UnsafeCredentialError()
        if not _reference(text[start:end]):
            spans.append((start, end, "authorization"))
    for match in _XML.finditer(text):
        if not _reference(match["value"]):
            spans.append((*match.span("value"), _kind(match["name"])))
    for match in _XML_SETTING.finditer(text):
        value = re.search(r"\bvalue\s*=\s*([\"'])(.*?)\1", match.group(), re.IGNORECASE)
        if value and not _reference(value[2]):
            spans.append((match.start() + value.start(2), match.start() + value.end(2), "secret"))
    for pattern, kind in ((_TOKEN, "token"), (_URL, "password")):
        for match in pattern.finditer(text):
            start, end = match.span("value") if "value" in match.groupdict() else match.span()
            marker = _MARKER.match(text, start)
            if marker:
                continue
            if not _reference(text[start:end]):
                spans.append((start, end, kind))
    covered = iter(
        sorted(
            [(m.start(), m.end()) for m in _MARKER.finditer(text)] + [(a, b) for a, b, _ in spans]
        )
    )
    interval = next(covered, None)
    assignment_end = 0
    yaml_values: dict[int, tuple[int, int]] | None = None
    for match in _ASSIGN.finditer(text):
        while interval is not None and interval[1] <= match.start():
            interval = next(covered, None)
        if match.start() < assignment_end or (
            interval is not None and interval[0] <= match.start()
        ):
            continue
        if "authorization" in match["name"].lower():
            continue
        value_start = match.end()
        annotation = _PARAMETER_TYPE.match(text, value_start)
        if annotation:
            line_start = (
                max(text.rfind("\n", 0, match.start()), text.rfind("\r", 0, match.start())) + 1
            )
            if _PARAMETER_PREFIX.fullmatch(text, line_start, match.start()):
                value_start = annotation.end()
                if text[value_start] != "=":
                    continue
                value_start += 1
                while value_start < len(text) and text[value_start] in " \t":
                    value_start += 1
        reference = _CODE_REFERENCE.match(text, value_start)
        if not reference and "=" in text[match.end("name") : value_start]:
            reference = _CODE_SUBSCRIPT_REFERENCE.match(text, value_start)
        if reference:
            rest = _line_tail(text, reference.end())
            if rest and not rest.startswith(("#", "//", ";", ",", "}", "]", ")")):
                raise UnsafeCredentialError()
            continue
        line_start = max(text.rfind("\n", 0, match.start()), text.rfind("\r", 0, match.start())) + 1
        yaml_plain = bool(
            ":" in text[match.start("name") + len(match["name"]) : match.end()]
            and re.fullmatch(r"[ \t]*(?:-[ \t]+)?[\"']?", text[line_start : match.start()])
        )
        if yaml_plain and yaml_values is None:
            yaml_values = _yaml_assignment_values(text)
        parsed = yaml_values.get(match.start()) if yaml_plain and yaml_values else None
        if parsed is not None:
            start, end = parsed
            if start == end:
                continue
            if (
                start != value_start
                or _LINE_BREAK.search(text, start, end)
                or text[start : start + 1] in {"&", "*", "!"}
            ):
                raise UnsafeCredentialError()
            if text[start : start + 1] in {"'", '"'}:
                start, end = start + 1, end - 1
        else:
            start, end = _value_span(text, value_start, yaml_plain=yaml_plain)
        quoted = text[value_start : value_start + 1] in {"'", '"', "`"}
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
        value = text[start:end]
        if not value and start < len(text):
            following = text[start:].lstrip("\r\n")
            if following and not re.match(r"[A-Za-z_][\w-]*[ \t]*:", following):
                raise UnsafeCredentialError()
        if _reference(value, literal=quoted):
            continue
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
        if not quoted and rest.startswith((",", "&")):
            if not re.match(r",[ \t]*(?:[\"']?[\w.-]+[\"']?[ \t]*[:=]|[}\]])", text[end:]):
                raise UnsafeCredentialError()
        if not quoted and rest and not rest.startswith(("#", "//", ";", ",", "}", "]", ")")):
            raise UnsafeCredentialError()
        if not quoted and not _TEMPLATE.fullmatch(value) and any(char in value for char in "([{\\"):
            raise UnsafeCredentialError()
        kind = _kind(match["name"])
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


def protect_text(text: str, *, source_file: str | None = None, line_start: int = 1) -> str:
    """Keep unaffected text and line endings verbatim; replace credential values."""
    return protect_record(
        {"text": text, "source_file": source_file, "line_start": line_start},
        identities=("source_file",),
    )["text"]


def require_safe_identity(*values: str | None) -> None:
    """Reject unsafe identities rather than rename them and collide with other records."""
    for value in values:
        if isinstance(value, str) and _spans(value):
            raise UnsafeCredentialError()


def protect_record(record: dict[str, Any], *, identities: tuple[str, ...] = ()) -> dict[str, Any]:
    """Filter text and metadata, including copies within this record.

    Call before validation, deduplication, derived IDs, previews, or embeddings.
    Identity changes reject the entire record. Nested metadata uses the same policy.
    """
    originals: set[str] = set()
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
            for start, end, _ in spans_for(value):
                raw = value[start:end]
                if raw:
                    originals.add(raw)
                    # With no escapes, Python literal concatenation can only invent copies.
                    if "\\" not in raw:
                        continue
                    for delimiter in ('"""', "'''", "'"):
                        if value.endswith(delimiter, 0, start) and value.startswith(delimiter, end):
                            break
                    else:
                        delimiter = '"'
                    try:
                        decoded = ast.literal_eval(delimiter + raw + delimiter)
                        if isinstance(decoded, str) and decoded:
                            originals.add(decoded)
                    except (ValueError, SyntaxError):
                        pass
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

    def copy_pattern(values: Iterable[str]) -> re.Pattern[str] | None:
        copies = sorted(values, key=lambda v: (-len(v), v))
        return (
            re.compile(r"(?<![^\W_])(?:" + "|".join(map(re.escape, copies)) + r")(?![^\W_])")
            if copies
            else None
        )

    metadata_copies = copy_pattern(originals)
    text_copies = copy_pattern(
        original for original in originals if not original.isalpha() and not original.isdecimal()
    )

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

    line = record.get("line_start", 1)
    reliable_line = type(line) is int and line > 0
    source = safe_source(record.get("source_file")) if reliable_line else None
    line = line if reliable_line else 1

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
            if not spans and _valid_temporal(value, name):
                return value
            if _NAME_FULL.fullmatch(name) and not _reference(value):
                return _replace(value, [(0, len(value), _kind(name))], source, line)
            if not field_name and value in originals and not _reference(value):
                return _replace(value, spans or [(0, len(value), "secret")], source, line)
            copies = text_copies if name in {"text", "content", "document"} else metadata_copies
            if not field_name and copies:
                labels = [m.span("name") for m in _ASSIGN.finditer(value)]
                labels.extend(m.span() for m in _MARKER.finditer(value))
                label_spans = iter(sorted(labels))
                label = next(label_spans, None)
                for match in copies.finditer(value):
                    while label is not None and label[1] <= match.start():
                        label = next(label_spans, None)
                    if label is None or label[0] > match.start():
                        spans.append((match.start(), match.end(), "secret"))
            return _replace(value, spans, source, line)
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
