# Project-scoped search-only MCP

The accepted [shared search decision](../decisions/search/shared-owner.json)
covers both shared-owner and per-process enforcement.

Project scoping is opt-in. Without the new options, existing per-process and
owner behavior is unchanged. Scoped servers expose only `mempalace_search`;
combining scoping with a broader tool selection is refused at startup.

## Server configuration

Use a server-owned JSON file, selected by an absolute path in trusted server argv:

```json
{
  "version": 1,
  "related_wing_groups": [["app", "shared-lib"], ["docs", "website"]],
  "allowed_wings": ["app", "shared-lib", "docs", "website"]
}
```

`allowed_wings` is optional: when present it is a ceiling intersected with the
project's set, including when it is empty. Names are exact stored wing names.
The allowed set contains the project's wing and every member of each group
containing that wing. This is symmetric, deterministic, and **not transitive**:
with `[a,b]` and `[b,c]`, a gets a/b, b gets a/b/c, c gets b/c. Groups never arise
from client input, tunnels, KG links or semantic similarity. No policy file means
own-wing only. The file is read once per request so changes apply to the next
request without reconnecting; replace it atomically. A missing/unreadable file,
invalid JSON/schema/version, unknown keys, invalid names or exceeded bounds
refuses the whole request with `scope_unavailable`. There is no fallback policy.
Only regular, non-symlink policy files are read, with a bounded nonblocking
descriptor check; a FIFO/device/directory refuses immediately. Relative paths
are rejected at startup so project cwd cannot select policy.
Maximum file size: 64 KiB; at most 256 groups and 256 names per list; each name
is a nonblank UTF-8 string of at most 256 bytes without control characters.

Per-process server, resolving the project from its working directory:

```sh
MEMPALACE_PALACE_PATH=/ABS/FIXTURE/palace mempalace-code-mcp --tools=search \
  --project-scope --search-scope-config /ABS/server/search-scope.json
```

Shared owner (the owner must require scope, including for old attachments):

```sh
mempalace-code-mcp --search-server /ABS/private/search.sock --palace /ABS/FIXTURE/palace \
  --project-scope --search-scope-config /ABS/server/search-scope.json
mempalace-code-mcp --tools=search --search-owner /ABS/private/search.sock --project-scope
```

The attachment discovers its local identity and sends facts in the private
request's optional `project_identity` field. The owner resolves those facts and
reads **its own** policy for each call. An attachment cannot supply policy or an
allowed set. A scoped owner refuses missing identity even from an unscoped
attachment or a direct socket caller. An identity sent to an older-style owner
running this implementation still activates own-wing scoping; configure scope
and policy on the owner to make it mandatory for every caller. Attachments reject
`--search-scope-config`: the policy belongs to the owner. Never remove the
owner's `--project-scope` during a scoped deployment.

## Project identity version 2

For a client without MemPalace, pass one argv element:

```text
--project-identity mempalace-project-v2:FOLDER_HEX:ORIGIN_HEX:WING_HEX:KIND
```

The identity is ASCII, at most 10 KiB, with exactly these five colon-separated
fields. Hex fields decode to UTF-8 without NUL. `FOLDER` is the project-root
basename (nonblank, at most 256 bytes, no slash, backslash, CR/LF). `ORIGIN` is
the credential-free repository basename (at most 4096 bytes; empty permitted).
Full URLs are unnecessary and must not be forwarded. `WING` is the declared
wing text (at most 256 bytes; empty means no declared wing). `KIND` is exactly:

- `plain`: apply mining's `configured_wing` to a nonblank declaration, otherwise
  mining's shared `derive_wing_from_facts` using origin, then folder.
- `dotnet`: apply mining's `configured_wing` with `dotnet_structure` enabled.
  Without a nonblank declaration, refuse `project_unresolved`: remote facts lack
  solution selection. Declare the actual mining wing or use local mode.
- `resolved`: the local mining resolver already selected `WING`; require a
  nonblank value and preserve every code point for policy/storage comparison.
  Do not normalize it again.

Custom collectors with a YAML parser must convert numeric declarations to text
as mining does and send only these scalar facts. The server never parses client
YAML or opens a client-selected path. Unknown versions, including v1 (raw YAML),
unknown kinds and malformed/oversized fields refuse `project_unresolved`. There
is no v1 fallback; update collectors and server together before scoped use.

Local `--project-scope` walks cwd then its ancestors, stopping at the nearest
root with a regular initialized config or software project marker, including
`.git` files for worktrees. Nested initialized projects/package markers win over
an outer git root. Symlink markers are ignored. Mining's full resolver, including
solution selection, runs locally and sends its selected wing as `resolved`.
Invalid configuration never falls back to an outer project. A directory without
any project ancestor is unresolved.

The POSIX collector below needs no MemPalace or YAML parser and does **not**
validate YAML. Config bytes must be printable ASCII, TAB or LF; NUL, CR and all
other bytes (including non-ASCII text) refuse locally. It reads only unindented
`wing:` and `dotnet_structure:` lines. Each must have spaces after the colon and
match its complete scalar grammar, with optional trailing spaces. Duplicate or
malformed occurrences of either field refuse. Wing scalars are ASCII words
beginning with a letter/underscore (excluding YAML boolean/null words), or
canonical nonnegative decimal integers; `dotnet_structure` accepts only
`true|false`. Quotes, inline comments and TAB separators in these fields refuse.
Other fields are ignored after conservative line checks: the first content line
must be unindented (blank lines, comments and bare `---` document markers with an
optional comment are skipped). Unindented content must start with an ASCII
letter, digit or underscore, except `- ` or bare `-` items under the preceding
unindented empty `key:` (spaces or a comment may follow the colon), before any
indented value. Further items
and their indented content remain in that sequence until another unindented
content line. Quoted/complex keys, root flow mappings, merge keys, and key
anchors/tags therefore refuse. Spaces or TABs before the colon in either
identity key refuse, as does indented content following an identity declaration
before the next unindented content line. A quote opening a scalar must close on
that line and begin at the start of a key/value, after indentation, sequence
markers and at most one plain `key:` prefix. Quotes within an unquoted plain
key or scalar are ordinary text; quotes following anchors, tags or explicit
complex-key indicators refuse.
Bracketed collections must close on that line without quotes,
comments or nested brackets. The checks also apply inside other fields and room
lists, conservatively refusing some plain text punctuation. Ordinary `rooms:`
lists with `- name:`, `description:` and `keywords: []` remain supported. These
checks prevent alternate YAML keys and multiline values from making mining read
different identity facts; they do not validate YAML. No top-level `wing:` line
forwards an empty declaration for origin/folder fallback. Use a parser-equipped
collector or local mode for other scalar forms or non-ASCII configs.

A config that mining rejects can still yield the wing that the file itself
declares: these are deterministic client facts, not a YAML validity guarantee.
A client can already claim any project; scoping limits accidental/default
exposure, while the server owner's ceiling is the hard access boundary.

`git` is needed for origin discovery and validation of a lone `.git` marker;
`od`/`tr` encode bytes without shell escaping. The collector refuses origin bytes
outside printable ASCII, strips origin path/authority, refuses query/fragment URLs and scheme URLs without a path,
never forwards YAML, and rejects oversized files and symlinks. Its markers match
mining's, including regular,
non-symlink `*.sln` and `*.csproj` files (also hidden names), with the same
nearest-root rule. A config enabling `dotnet_structure` must declare a wing;
implicit solution selection refuses locally. Gates must bound input and forward
**one argv element or environment value**, never shell text.

Command output is captured with a sentinel and exactly one final LF removed;
any remaining LF in cwd or Git output refuses locally. Parent and folder names
use shell parameter expansion, avoiding `dirname`/`basename` output loss.

```sh
hex() { od -An -v -tx1 | tr -d ' \n'; }
newline='
'
single_line() {
  value=${1%x}
  case "$value" in
    *"$newline") value=${value%"$newline"} ;;
    *) return 1 ;;
  esac
  case "$value" in *"$newline"*) return 1 ;; esac
  printf %s "$value"
}
project_root=$(pwd -P && printf x) || exit 1
project_root=$(single_line "$project_root") || exit 1
while :; do
  found=false
  non_git_marker=false
  for marker in mempalace.yaml mempal.yaml .git pyproject.toml setup.py setup.cfg \
      package.json Cargo.toml go.mod pom.xml build.gradle build.gradle.kts Gemfile composer.json; do
    if [ ! -L "$project_root/$marker" ] && \
       { [ -f "$project_root/$marker" ] || { [ "$marker" = .git ] && [ -d "$project_root/.git" ]; }; }; then
      found=true
      [ "$marker" = .git ] || non_git_marker=true
    fi
  done
  for pattern in '*.sln' '*.csproj'; do
    for marker_path in "$project_root"/* "$project_root"/.*; do
      # shellcheck disable=SC2254
      case "${marker_path##*/}" in $pattern) ;; *) continue ;; esac
      if [ ! -L "$marker_path" ] && [ -f "$marker_path" ]; then
        found=true
        non_git_marker=true
      fi
    done
  done
  [ "$found" = true ] && break
  [ "$project_root" != / ] || exit 1
  project_root=${project_root%/*}
  [ -n "$project_root" ] || project_root=/
done
if [ "$non_git_marker" = false ]; then
  git_root=$(git -C "$project_root" rev-parse --show-toplevel 2>/dev/null && printf x) || exit 1
  git_root=$(single_line "$git_root") || exit 1
  [ "$git_root" = "$project_root" ] || exit 1
fi
project_folder=${project_root##*/}
project_origin=
if [ -e "$project_root/.git" ]; then
  if origin_output=$(git -C "$project_root" remote get-url origin 2>/dev/null && printf x); then
    project_origin=$(single_line "$origin_output") || exit 1
    [ "$(printf %s "$project_origin" | LC_ALL=C tr -d '\040-\176' | wc -c)" -eq 0 ] || exit 1
    project_origin=$(printf %s "$project_origin" | LC_ALL=C awk '
      /[?#]/ { exit 1 }
      {
        sub(/^[[:space:]]+/, "")
        sub(/[[:space:]]+$/, "")
        if ($0 ~ /^[A-Za-z][A-Za-z0-9+.-]*:\/\//) {
          sub(/^[^:]*:\/\//, "")
          slash=index($0, "/")
          if (!slash) exit 1
          $0=substr($0, slash + 1)
          if ($0 ~ /^\/*$/) exit 1
        }
        sub(/\/+$/, "")
        sub(/^.*\//, "")
        sub(/^.*:/, "")
        print
      }
    ') || exit 1
  fi
fi
project_wing=
project_kind=plain
for config_name in mempalace.yaml mempal.yaml; do
  config_file=$project_root/$config_name
  if [ -e "$config_file" ]; then
    [ ! -L "$config_file" ] && [ -f "$config_file" ] || exit 1
    [ "$(wc -c < "$config_file")" -le 16384 ] || exit 1
    [ "$(LC_ALL=C tr -d '\011\012\040-\176' < "$config_file" | wc -c)" -eq 0 ] || exit 1
    project_fields=$(LC_ALL=C awk '
      function closed_line(text, i, c, quote, closing, found, prefix) {
        prefix=text
        sub(/^[ \t]*/, "", prefix)
        while (sub(/^-[ \t]+/, "", prefix)) {}
        if (prefix ~ /^[?:]([ \t]|$)/) return 0
        for (i=1; i<=length(text); i++) {
          c=substr(text, i, 1)
          if (c == "#" && (i == 1 || substr(text, i-1, 1) ~ /[ \t]/)) return 1
          if (c == "\"" || c == "\047") {
            prefix=substr(text, 1, i-1)
            sub(/^[ \t]*/, "", prefix)
            while (sub(/^-[ \t]+/, "", prefix)) {}
            sub(/^.*:[ \t]+/, "", prefix)
            if (prefix != "") {
              if (prefix ~ /^[&!]/) return 0
              continue
            }
            quote=c
            found=0
            for (i++; i<=length(text); i++) {
              c=substr(text, i, 1)
              if (quote == "\"" && c == "\\") { i++; continue }
              if (c != quote) continue
              if (quote == "\047" && substr(text, i+1, 1) == quote) { i++; continue }
              found=1
              break
            }
            if (!found) return 0
          } else if (c == "[" || c == "{") {
            closing=(c == "[" ? "]" : "}")
            found=0
            for (i++; i<=length(text); i++) {
              c=substr(text, i, 1)
              if (c == closing) { found=1; break }
              if (index("[]{}\"\047#", c)) return 0
            }
            if (!found) return 0
          } else if (c == "]" || c == "}") return 0
        }
        return 1
      }
      /^[ \t]*($|#)/ { next }
      /^---([ \t]+#.*)?[ \t]*$/ { sequence_key=0; next }
      {
        if ($0 ~ /^[ \t]/) {
          if (!content || identity_field) { bad=1; exit }
          if (sequence_key == 1) sequence_key=0
        } else {
          content=1
          identity_field=0
          if ($0 ~ /^-( |$)/) {
            if (!sequence_key) { bad=1; exit }
            sequence_key=2
          } else {
            if ($0 !~ /^[A-Za-z0-9_]/) { bad=1; exit }
            key_line=$0
            sub(/[ \t]+#.*/, "", key_line)
            sequence_key=0
            if (sub(/: *$/, "", key_line)) sequence_key=(key_line !~ /:[ \t]/)
          }
        }
        if (!closed_line($0)) { bad=1; exit }
      }
      /^(wing|dotnet_structure)[ \t]+:/ { bad=1; exit }
      /^wing: +([A-Za-z_][A-Za-z0-9_-]*|0|[1-9][0-9]*) *$/ {
        if (++count > 1) { bad=1; exit }
        identity_field=1
        wing=$0
        sub(/^wing: +/, "", wing)
        sub(/ *$/, "", wing)
        if (tolower(wing) ~ /^(true|false|yes|no|on|off|null)$/) { bad=1; exit }
        next
      }
      /^dotnet_structure: +(true|false) *$/ {
        if (++dotnet_count > 1) { bad=1; exit }
        identity_field=1
        dotnet=$0
        sub(/^dotnet_structure: +/, "", dotnet)
        sub(/ *$/, "", dotnet)
        next
      }
      /^(wing|dotnet_structure):/ { bad=1; exit }
      END {
        if (bad) exit 1
        print wing ":" (dotnet == "true" ? "dotnet" : "plain")
      }
    ' "$config_file") || exit 1
    project_wing=${project_fields%:*}
    project_kind=${project_fields##*:}
    break
  fi
done
[ "$project_kind" != dotnet ] || [ -n "$project_wing" ] || exit 1
[ "$(printf %s "$project_folder" | wc -c)" -le 256 ] || exit 1
[ "$(printf %s "$project_origin" | wc -c)" -le 4096 ] || exit 1
[ "$(printf %s "$project_wing" | wc -c)" -le 256 ] || exit 1
project_identity="mempalace-project-v2:$(printf %s "$project_folder" | hex):$(printf %s "$project_origin" | hex):$(printf %s "$project_wing" | hex):$project_kind"
# In a local test (the remote gate forwards this same single value):
mempalace-code-mcp --tools=search --project-identity "$project_identity"
```

Client-supplied identity is a claim. It reduces accidental/default exposure; a
client can claim another project. Use the server's `allowed_wings` ceiling as the
hard boundary for a host or trust domain, with a separate owner/policy binding
when ceilings differ. The SSH gate and identity collection on client machines
belong to the infrastructure owner; this repository does not deploy them.

## Failure results and rollback

Unresolvable project: non-retryable `project_unresolved`. Bad server policy:
non-retryable `scope_unavailable`. Explicit wing outside the allowed set:
non-retryable `scope_denied`, identical whether that wing exists or not, with no
wing names, counts or hits in the error. An allowed but absent wing, empty ceiling,
or no matching room returns successful `results: []`. Scoped searches skip global
taxonomy suggestions and return only their scoped hit metadata; store failures
use the fixed `scope_unavailable` result. Transport/schema errors retain the
existing invalid-params/unavailable behavior. Fix facts/policy and retry explicitly;
there is no automatic replay. Every successful call applies an exact multi-wing
storage predicate before ranking and limit, not a global top-k post-filter.

Rollback from a shared owner to per-process search keeps `--project-scope` (or
`--project-identity`) and the same `--search-scope-config` on the per-process
server; remove only `--search-owner`. Restore the previously qualified package
only together with a gate that refuses scoped sessions until enforcement is
available. Removing the scope options restores historical global search and is
not a scope-preserving rollback.
