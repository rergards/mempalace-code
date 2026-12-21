"""Line-oriented Rust indexing when no matching grammar is available."""

import re
from collections.abc import Iterator

_NAME = r"(?:r#)?[^\W\d]\w*"
_VISIBILITY = r"(?:pub(?:\s*\([^)]*\))?\s+)?"
_ITEM = (
    _VISIBILITY
    + r"(?:(?:unsafe|async|default|extern|auto)\s+|const\s+(?=(?:unsafe|extern|fn)\b))*"
    + r"(?:(?P<impl>impl)\b|"
    + r"(?P<kind>fn|struct|enum|union|trait|type|mod|const|static(?:\s+mut)?|macro_rules!|macro)"
    + rf"(?:(?<=!)\s*|\s+)(?P<name>{_NAME}))"
)
RUST_BOUNDARY = re.compile(r"^(?:#\[|" + _ITEM + ")", re.MULTILINE)

# Skip a whole literal before looking for another comment opener, and vice versa.
# A lifetime ('a) has no closing quote and must not consume the following braces.
_TOKEN = re.compile(
    r"""//[^\n]*|/\*|(?:[bc]?r)(#{0,255})"|"(?:\\.|[^"\\])*+"?|'(?:\\.|[^'\\\n])'""", re.S
)
_COMMENT = re.compile(r"/\*|\*/")
_ATTRIBUTE = re.compile(r"#\s*\[")
_BRACKET = re.compile(r"[\[\]]")
_HEADER_LIMIT = 4096


def _balanced_end(text: str, start: int, tokens: re.Pattern, opener: str) -> int:
    depth = 1
    for token in tokens.finditer(text, start):
        depth += 1 if token[0] == opener else -1
        if not depth:
            return token.end()
    return len(text)


def _masked_source(text: str) -> tuple[str, set[int]]:
    """Hide non-code and attributes, recording newlines inside multiline spans."""
    chars = list(text)
    continued: set[int] = set()

    def mask(start: int, end: int) -> None:
        span = text[start:end]
        continued.update(start + m.start() for m in re.finditer("\n", span))
        chars[start:end] = re.sub(r"[^\n]", " ", span)

    pos = 0
    while match := _TOKEN.search(text, pos):
        pos = match.end()
        if match[0] == "/*":
            pos = _balanced_end(text, pos, _COMMENT, "/*")
        elif match[1] is not None:
            close = '"' + match[1]
            end = text.find(close, pos)
            pos = end + len(close) if end >= 0 else len(text)
        mask(match.start(), pos)
    code = "".join(chars)
    pos = 0
    while attr := _ATTRIBUTE.search(code, pos):
        pos = _balanced_end(code, attr.end(), _BRACKET, "[")
        # An outer attribute still applies across blank lines and masked comments.
        while pos < len(code) and code[pos].isspace():
            pos += 1
        mask(attr.start(), pos)
    return "".join(chars), continued


def _type_head(header: str) -> tuple[str, int]:
    """Strip generic arguments and locate the body, skipping braced const arguments."""
    depth = 0
    braces = 0
    brackets = 0
    outer = []
    end = len(header)
    for i, char in enumerate(header):
        if brackets or char == "[":
            # Array lengths can contain braces, comparisons and other type syntax.
            if char == "[":
                brackets += 1
            elif char == "]":
                brackets -= 1
            if not depth:
                outer.append(char)
        elif char == "{" and depth:
            braces += 1
        elif braces:
            if char == "}":
                braces -= 1
        elif char == "<":
            depth += 1
        elif char == ">" and depth and header[i - 1] != "-":
            depth -= 1
        elif not depth:
            if char in "{;":
                end = i
                break
            outer.append(char)
    return "".join(outer), end


def _impl_target(header: str, *, standalone: bool = False) -> str:
    text = re.split(r"\bwhere\b", header, maxsplit=1)[0]
    # Historically extract_symbol("impl Display for Config", "rust") returns Display.
    parts = re.split(r"\bfor\b", text, maxsplit=1)
    target = (parts[0] if standalone else parts[-1]).strip()
    # Never use an identifier from inside a composite type as its name.
    if "[" in target or "(" in target:
        array = re.fullmatch(rf"\[\s*({_NAME})(?:\s*;\s*({_NAME}|\d+))?\s*\]", target)
        if not array:
            return ""
        return f"[{array[1]}; {array[2]}]" if array[2] else f"[{array[1]}]"
    names = re.findall(_NAME, target)
    return names[-1] if names else ""


def impl_name(header: str) -> str:
    """Extract the same target name from a tree-sitter type node."""
    if len(header) > _HEADER_LIMIT:
        return ""
    code, _ = _masked_source(header)
    return _impl_target(_type_head(code)[0])


def declarations(content: str, *, standalone: bool = False) -> Iterator[tuple[int, str, str]]:
    """Yield declaration starts and metadata. Only item lists can contain more items."""
    code, continued = _masked_source(content)
    scopes = ["mod"]
    pending = None
    leading = 0
    offset = 0
    body_start = 0
    source = content.split("\n")
    for i, line in enumerate(code.split("\n")):
        stripped = line.lstrip()
        continuation = offset - 1 in continued
        start = offset + len(line) - len(stripped)
        offset += len(line) + 1
        if not stripped:
            # A multiline comment keeps the owner of its opening line.
            if continuation:
                if leading == i:
                    leading = i + 1
            elif not source[i].strip() or source[i].lstrip().startswith(("//!", "/*!")):
                leading = i + 1
            continue
        parent = scopes[-1]
        match = RUST_BOUNDARY.match(stripped) if parent and pending is None else None
        if match:
            if match["impl"] or match["kind"] == "trait":
                pos = start + match.end()
                header, length = _type_head(code[pos : pos + _HEADER_LIMIT])
                body_start = pos + length
                if match["impl"]:
                    name, kind = _impl_target(header, standalone=standalone), "impl"
                else:
                    name, kind = match["name"], "trait"
            else:
                name, kind = match["name"], match["kind"].split()[0]
                if kind == "fn":
                    method = parent in ("trait", "impl") or (standalone and source[i][0].isspace())
                    kind = "method" if method else "function"
                elif kind == "macro_rules!":
                    kind = "macro"
            # Do not promote const parameters in multiline generic signatures.
            pending = kind if kind in ("mod", "trait", "impl") else ""
            if name and name != "_":
                if (
                    standalone
                    and kind == "mod"
                    and stripped[match.end() :].lstrip().startswith(";")
                ):
                    kind = "mod_header"
                yield leading, name, kind
        leading = i + 1
        for token in re.findall(r"[{}()\[\];]", stripped[max(0, body_start - start) :]):
            if token == "{":
                scopes.append(pending or "")
                pending = None
            elif token in "([":
                scopes.append("")
            elif token == ";":
                if scopes[-1]:
                    pending = None
            elif len(scopes) > 1:
                scopes.pop()
