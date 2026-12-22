# How mempalace-code Search Works

Search combines **whole-query literal matches** with **semantic vector search**.
Use the identifier alone to find a diagnostic such as `parcel_route_conflict`.
For a question like "how does authorization work", semantic search can find
a file that defines `login()` without mentioning authorization.

## Finding and verifying a literal

```bash
mempalace-code search parcel_route_conflict --wing demo --results 3 --json
mempalace-code read src/routes.py --wing demo --start 35 --end 35
mempalace-code search '"could not open the selected file"' --wing demo
```

Use the returned `source_file`, wing and line in the second command. A promoted
hit might include `"literal_match": {"field": "text", "exact_case": true, "line": 35}`.
The optional line identifies a recognized symbol declaration or the first
matching stored line when a range is available. The outer `line_range` still
covers the chunk. A `source_file` or `symbol_name` match identifies metadata
and may have no occurrence in the text.
Inspect the returned text when lines are unavailable. CLI `--compact` provides
a read command for the full chunk. To read just the matching line, use its
number for both `--start` and `--end`. In MCP, use `mempalace_read` if enabled.

`similarity` (CLI `Match`) always reports cosine similarity. A literal can lead
even with a low score. Filing `provenance` describes the indexed copy. Neither
search nor read checks the current working tree. Verify against the source
revision you need, and refresh the index if it has changed.

### What the literal check found

Successful CLI searches, Python `search_memories` and `code_search` calls, and
both MCP search tools report `literal_evidence` once per response. In JSON it
sits alongside `query`, `filters` and `results`.

| Value | Meaning |
| --- | --- |
| `not_checked` | No literal signal. The check was skipped or unavailable, for example for ordinary prose or an empty candidate set. |
| `no_match_returned` | The check ran and no returned hit carries `literal_match`. The literal may still occur in the index or checkout. Verify in the checkout before concluding absence. |
| `match_returned` | At least one returned hit carries `literal_match`. Inspect its field and the current source. |

Checking the local candidate window counts even when no wider scan is needed.
The value describes only the returned hits after scope, wing, room, path and
other filters, duplicate suppression and the result limit. Search has no page
offset. A match outside this set or a phrase split across chunks can be missed.
An empty result is `not_checked` if filtering stopped the check and
`no_match_returned` if a check ran before the last hit was filtered out.
Errors and refusals carry no verdict. Treat a missing field from an older
server as no signal. None of these values alone calls for another search.

### When the first result is weak evidence

For an exact name, check the spelling and the matched field before trusting
the first hit. A search for `InvoiceTaxResolverV3` can rank
`InvoiceTaxResolverV2` first with high similarity. If no hit carries
`literal_match` and the results show only the older name, report
“no evidence for V3 in these results”. The score alone cannot establish
that V3 exists. Even an exact text match can be a call or a fenced example
when you need the definition.

For a concept, inspect what the passage says. A query for `retry-budget`
can find “The retry budget is four attempts” without a literal match.
For a question about a particular station or route, check that the passage
names the right one. A shared topic alone is weak evidence.

For a current answer, compare the cited lines with the intended checkout.
Deleting or editing a file can leave the same literal, score and
`provenance` in search until the next successful refresh. A stored
`read` can repeat the old lines. If you cannot check the revision, describe
the result as indexed evidence with freshness unverified.

## The Algorithm in 5 Steps

1. **During mining** (`mempalace-code mine`), every source file is split into chunks. Each chunk is passed through the `all-MiniLM-L6-v2` model, which converts the text into a **384-dimensional vector** — a numeric fingerprint of its meaning. The vector is stored in LanceDB alongside metadata (`wing`, `room`, `source_file`, `language`, `symbol_name`, `symbol_type`). Markdown drawers also store section metadata (`heading`, `heading_level`, `heading_path`, `doc_section_type`) and flags for Mermaid diagrams, fenced code blocks, and tables.

2. **At query time**, the query string (e.g. `"detect language file extension"`) goes through the same model and produces another 384-dimensional vector in the same semantic space.

3. **LanceDB runs an exact nearest-neighbor scan.** MemPalace builds no vector index, so every query is compared with every stored vector that passes the filters, using LanceDB's default metric: squared Euclidean (L2) distance. All vectors are L2-normalized, so that distance equals `2 - 2 × cosine similarity`, and ranking by it is exactly ranking by cosine similarity. Vectors that point in similar directions represent similar meanings. The scan is exact, so it never misses a closer match the way an approximate (ANN) index can; its cost grows linearly with the number of rows scanned.

4. **Optional filters** are applied as standard SQL `WHERE` predicates. MemPalace uses LanceDB's default pre-filtering, so every filter narrows the candidate rows before the vector scan ranks them: `wing` / `room` everywhere, and `language`, `symbol_type`, `symbol_name`, and `file_glob` in `code_search`. `symbol_name` (case-insensitive substring) and `file_glob` (`fnmatch` against the stored path; a glob that does not start with `/` or `*` also matches the end of the stored path at a `/` boundary, so repo-relative globs such as `src/*.py` or `storage.py` work) are resolved first with a metadata-only scan of the distinct stored symbol names or paths, then applied as an `IN` predicate, so a filter finds every matching chunk however far down the vector ranking it sits. A filter that matches nothing returns an empty result without a vector query.

5. **Top-N results are returned** with a `similarity` score: the cosine similarity between the query and the chunk, computed from the distance as `1 - distance / 2` and rounded to 3 decimals. It ranges from -1.0 to 1.0: 1.0 is the same direction (identical text), about 0.0 is unrelated, and negative values point in opposite directions. Programmatic search returns the drawer `id` and the stored metadata with each hit so agents can cite the file, symbol, language, line range, and Markdown section path when available, and can pass the `id` to `mempalace_delete_drawer`. CLI `search`, `search_memories()`, `mempalace_search` and code search can put up to two literal hits ahead of the semantic results. The remaining plain hits follow cosine order. Code search can also rerank .NET project-file and CamelCase queries and optionally apply `rerank="hybrid"` token overlap. The literal prefix stays in place. Duplicate checks keep their own full-drawer equality and cosine rules.

### Filtering Rust projects

In `mempalace_code_search`, use `language="rust"` to select `.rs` files.
Use `symbol_type="function"` for free functions, including those in inline
modules, and `method` for functions in traits and impls. To find
`impl Display for Config`, use `symbol_type="impl"` and `symbol_name="Config"`.
Both the built-in scanner and Tree-sitter use the target type's name without
generic arguments or its module path. Other Rust filters include `mod`,
`macro`, `const` and `static`. If a complex declaration has no symbol,
search by language alone and inspect the stored lines.

### How literal candidates enter the results

- Unquoted prose uses semantic search alone, including short phrases like
  `how to deploy`, plain words like `model` and mixed questions that mention
  code. To request a literal, include double quotes in the query itself, as in
  `mempalace-code search '"data model"'`. The single quotes preserve the double
  quotes in the shell. An unmatched outer double quote skips the literal pass.
- Search also checks unquoted code-like tokens such as `job_id`, `QueueWorker`,
  `HTTP`, `Q42`, `build-step`, `client.send` and `src/file.py`. It looks for
  identifier or path punctuation, an uppercase letter after the first character,
  or a mix of letters and digits. A one- or two-word label followed by a colon,
  spaces and a message (for example `parser: missing input`) also qualifies.
  Use quotes for other diagnostics and for queries ending in a question mark.
- After trimming the query and removing one pair of outer double quotes,
  the literal must have 2–256 printable characters including a letter or digit.
  For text, a letter, digit or underscore at either
  end requires a word boundary there. A symbol must match in full. A filename
  or relative path can match a suffix starting at a directory boundary.
- The same filters, including any project scope, apply before **both** candidate
  limits. Search reuses a window that returns fewer rows than requested.
  Distinct exact-case file hits or recognized symbol declarations can fill
  the literal prefix directly. For a prefix filled by exact text matches,
  search still checks metadata for higher-priority files and symbols.
  Otherwise LanceDB checks text and metadata independently
  of the semantic cutoff, using the same query vector to take the nearest
  eight matching rows, including case variants. If all eight differ in case,
  search checks for exact spelling separately with the same filters and limit.
  A continuation chunk can inherit the symbol name and include recursive
  calls. When references fill the window, search checks up to eight additional
  chunks matching both the symbol and text, in stored line order where the
  backend supports it. It scores these IDs under the same filters.
  Each extra scan is linear in the stored input and requires no extra index
  or re-mining. A missing identifier can still require a full filtered scan.
- Among these candidates, exact case wins, then file and symbol matches,
  with recognized declarations ahead of references. Search reuses the
  miner’s symbol detection on individual lines in the first 16,384 characters
  of the chunk, up to 512 characters per line. For unrecognized declarations
  it favors symbol occurrences with earlier stored lines. Cosine order
  breaks remaining ties.
  Search promotes one hit per distinct source in a wing,
  up to two, and fills the remaining slots without repeating drawer IDs.
  Only promoted hits carry `literal_match`. Common terms can have more matches
  than the window holds. For a known path or symbol, use `file_glob` or
  `symbol_name` in code search to narrow the pool first.
- Semantic results can still appear when the literal is absent. A literal
  split across chunks or missing from storage cannot be found by the text
  scan. Try just the identifier if the query mixes a question with a name.
  If you already know the path and lines, use `read` directly. Check the stored
  path and indexing rules below before relying on a semantic neighbor.

## Semantic candidate generation

```
  INDEXING (once, during mine)
  ────────────────────────────
                                                    ┌─────────────────┐
   file.py ──► chunker ──► "def detect_lang(path):  │  all-MiniLM-L6  │
                            ext = path.suffix..."──►│  (384-dim model)│
                                                    └────────┬────────┘
                                                             │
                                                    [0.12, -0.48, ..., 0.31]
                                                             │
                                                             ▼
                                           ┌─────────────────────────────┐
                                           │          LanceDB            │
                                           │  ┌───────┬──────┬────────┐  │
                                           │  │vector │ wing │ room   │  │
                                           │  ├───────┼──────┼────────┤  │
                                           │  │ [..]  │memp..│miner   │  │
                                           │  │ [..]  │auto..│cmd     │  │
                                           │  │ [..]  │wh40..│frontend│  │
                                           │  └───────┴──────┴────────┘  │
                                           └─────────────────────────────┘


  QUERY (every search)
  ────────────────────
                                                    ┌─────────────────┐
   "detect language by extension"  ────────────────►│  all-MiniLM-L6  │
                                                    └────────┬────────┘
                                                             │
                                                    [0.15, -0.44, ..., 0.29]   ← query vector
                                                             │
                                                             ▼
                                           ┌─────────────────────────────┐
                                           │   LanceDB exact kNN scan    │
                                           │                             │
                                           │   WHERE wing = 'mempalace'  │  ← filter
                                           │   ORDER BY l2_sq(v,q)       │  ← ranking
                                           │   LIMIT 5                   │  ← top-N
                                           └────────────┬────────────────┘
                                                        │
                                                        ▼
                                    ┌──────────────────────────────────────┐
                                    │ [1] mempalace / miner                │
                                    │     source: languages.py  sim: 0.698 │
                                    │     def detect_language(path): ...   │
                                    │                                      │
                                    │ [2] mempalace / language_catalog     │
                                    │     source: language_catalog.py      │
                                    │     sim: 0.676                       │
                                    │     _EXTENSION_LANG_MAP = { ... }    │
                                    │                                      │
                                    │ [3] ...                              │
                                    └──────────────────────────────────────┘
```

## Key Details

- **The model runs locally after setup.** `mempalace-code init` or `mempalace-code fetch-model` downloads the canonical 384d MiniLM ONNX artifact once. Indexing and search use CPU FastEmbed with normalized vectors and validate immutable provenance under `$HF_HOME/mempalace-fastembed/all-MiniLM-L6-v2-v1/` before cached offline loading.
- **Only the first 256 tokens of a chunk are embedded.** The model's context window is 256 tokens (~1000 characters of prose); anything after that is silently truncated before embedding. The chunker (`mempalace_code/mining/chunkers.py`) cuts on structural boundaries (`def`, `class`, headings) so each drawer is one logical unit: every named declaration, including each method of a class, starts its own drawer (unnamed declarations such as constants under 400 characters together may share one), other content merges up to 2500 characters, and nothing exceeds 4000 — an oversized declaration is split at blank lines, then lines, and a single line longer than 4000 characters is cut into pieces. A chunk longer than the window is still stored and returned verbatim, but only its opening part shapes its vector.
- **Drawers are exact source slices.** Each mined drawer is a contiguous run of source lines stored byte-for-byte (indentation included) with its `line_start`/`line_end`. Small blocks under 100 characters are merged into a neighbouring drawer rather than dropped, so `read` can recover stored non-blank lines independently of search rank. Continuation pieces of a split declaration keep its `symbol_name`; with tree-sitter, top-level code that follows a declaration (a large constant table, an `if __name__` block) is not treated as part of it.
- **Chunker versions trigger a re-chunk.** A normal incremental mine refreshes older Rust drawers without `--full`. Rust rows use `regex_structural_v4`, or `treesitter_v4` and `treesitter_adaptive_v3` with Tree-sitter. Other files keep their current strategies (`regex_structural_v3`, `treesitter_v3`, `treesitter_adaptive_v2` or `dotnet_project_xml_v2`). Switching optional parsers alone does not refresh current rows. Use `--full` to deliberately reprocess the project.
- **Euclidean distance on normalized vectors, equivalent to cosine.** Because every vector has length 1, only direction matters: the squared L2 distance LanceDB returns and the cosine similarity MemPalace reports rank results identically. `code_search` exposes the raw distance as `ranking.vector_distance`.
- **No approximate index.** Search is a flat, exact scan. MemPalace does not create an IVF-PQ or other ANN index, so there is no recall trade-off to tune.
- **Similarity is not a probability.** A score of 0.7 does not mean "70% match". Scores are only comparable *within the same query* — 0.7 beats 0.6 for the same query, but a 0.7 on one query and a 0.7 on another are not the same thing. The `mempalace_check_duplicate` threshold (default 0.9) uses the same cosine scale.
- **Older releases used a different scale.** Up to v1.14.2, scores were reported as `1 - distance`, which equals `2 × cosine - 1` and was often negative. An old score `s` corresponds to `(s + 1) / 2` on the current scale.
- **`wing` / `room` filters are cheap.** They are plain columns in LanceDB, evaluated as SQL predicates.
- **Language filters share the miner catalog.** `code_search(language=...)` validates against the same language labels the miner emits, and the MCP schema hint is generated from that catalog.
- **Some language labels are context-detected, not extension-only.** Kubernetes, Helm, and Ansible are assigned from file content or repository path context (`kind`/`apiVersion`, `Chart.yaml`/`values.yaml`/`templates/`, playbooks/roles/inventory). Helm templates are indexed as raw YAML/Go-template text; Ansible files are indexed statically without Jinja evaluation or inventory resolution.
- **Code-search reranking is bounded and local.** In `code_search`, project-file/symbol-intent queries overfetch a capped candidate pool and then rerank locally; plain search never applies this pass (`LanceStore.query(intent_rerank=False)`). `code_search(rerank="hybrid")` adds token-overlap scoring for cases where exact identifiers or package names matter, without changing embeddings or making network calls. Hybrid score components are reported rounded to 3 decimals.
- **Result counts are bounded.** CLI `search --results`, `mempalace_search` `limit`, and `code_search` `n_results` accept at most 50 hits: the CLI and MCP reject larger values (MCP with `-32602`), and the Python `search_memories()` / `code_search()` clamp them to 50. A count below 1 is rejected everywhere; the Python functions raise `InvalidArgumentError` (a `ValueError`). Note the argument order: `search_memories(query, palace_path, ...)` but `code_search(palace_path, query, ...)`; pass both by keyword when in doubt (a swapped call returns `No palace found` with a hint naming the order). A hit's `source_file` is `null` (`None`) for a drawer filed without a source, such as a manual or diary drawer. `mempalace-code search --json` prints one JSON object with the same hit shape as `search_memories()`; runtime errors are JSON too (exit 1, or 2 for an unknown wing/room), while argument errors such as `--results 100` exit 2 with the usual usage text on stderr.
- **Markdown location survives retrieval.** For `.md` files, `search_memories()` and `code_search()` results include `heading`, `heading_level`, `heading_path`, `doc_section_type`, `contains_mermaid`, `contains_code`, and `contains_table` when the drawer came from a headed section; hits without section metadata omit these fields. When the miner merges adjacent short sections into one drawer, `heading` and `heading_path` join the merged sections' values with ` | ` in document order and `heading_level` is the shallowest level.

- **MCP search count alias.** `mempalace_search` accepts `max_results` as an alias for
  `limit`, with the same range of 1 to 50 and default of 5. Supply either name.
  If both names are supplied, their values must match; conflicting values return
  JSON-RPC `-32602` before search. For example, `{"query": "storage", "max_results": 3}`
  requests three hits. This alias applies to `mempalace_search`.

## What Gets Indexed

`scan_project()` in `mempalace_code/mining/scanner.py` decides which files are passed to the chunker and embedder.
Files are skipped before any embedding happens if they match:

1. **Built-in hardcoded skips** — `node_modules`, `__pycache__`, `.git`, and similar common
   generated directories; `SKIP_FILENAMES` like `package-lock.json`, `mempalace.yaml`,
   and generated `entities.json`.
2. **App-level scan excludes** — configured in `~/.mempalace/config.json` as
   `scan_skip_dirs`, `scan_skip_files`, and `scan_skip_globs`. These run before the vector
   indexing pipeline and apply equally to `mempalace-code mine` and the auto-watcher.
   Watcher loops reload these rules between scan cycles, so app-level config edits
   apply to subsequent re-mines without a watcher restart.
3. **Gitignore rules** — applied when `respect_gitignore=True` (the default).
4. **Project-root technical directories** — `.tasks` and `.local` directly below the
   project root, where agents and tools keep task checkouts and temporary receipts. A
   same-named directory deeper in the project is scanned normally, and an
   `--include-ignored` root, subtree, or exact path still selects technical content.

The scanner walks the filesystem. A tracked file can still match an ignore
rule. Symlink entries and other non-regular sources are skipped, and the
default walk stops at nested Git checkouts. A working YAML file elsewhere
only establishes that its own source was filed.

Only files in the miner language/readability catalog are scanned by default, plus
extension-less files whose first line is a shebang naming a known interpreter
(bash/sh/zsh, Python, Node, Ruby, Perl). Recognized but structurally simple formats
fall back to adaptive line-count chunks. Unrecognized extensions are skipped by
normal scans and counted in the mine summary; an exact
`--include-ignored path/to/file.ext` override (project-relative, or an absolute path
inside the project) can force that one file through adaptive chunking, but it will
not create a first-class language label for `code_search(language=...)`.

After discovery, each file is read and classified before chunking:

- **Empty** (whitespace only) files produce no drawers. Every other file is indexed,
  however small — a short config file becomes one drawer.
- **Binary** content (NUL bytes, or mostly undecodable/control characters) is skipped
  even when the extension looks like source.
- **Too large** files, above `max_file_bytes` (1,000,000 bytes by default; set
  `max_file_bytes:` in `mempalace.yaml`, `0` disables the cap), are skipped.
- **Minified or generated** files are skipped for the suffixes `*.min.js`,
  `*.min.mjs`, `*.min.cjs` and `*.min.css`. The miner also skips script,
  stylesheet, JSON, HTML, XML or source map files with both a line longer
  than 4,000 characters and more than 1,000 decoded characters per nonblank
  line (total text length including separators divided by nonblank line count).
  Ordinary `.json` files are in the catalog, including short single-line JSON.
  Prose and other source files are never classified this way; a long
  line in them is stored in several drawers that share its line number, and `read`
  joins them back into the whole line.
- **Kubernetes Secret manifests** — YAML with a document that has a top-level
  `kind: Secret` and a `data:` or `stringData:` block — are skipped whole (every
  document in the file), because they hold credentials. Explicit YAML string tags on
  `kind` follow the same rule. Explicit inclusion still filters their values through
  the shared credential policy before chunking. Other indexable sources also pass
  through that policy; keep sensitive files excluded with `.gitignore` or
  `scan_skip_globs`, since unknown credential formats can escape recognition.
- Text that is not valid UTF-8 is decoded with a declared `coding:` cookie on its
  first two lines when there is one; otherwise undecodable bytes become U+FFFD and
  the file is reported. A UTF-8 byte-order mark is not stored, and a file that starts
  with a UTF-16 or UTF-32 byte-order mark is decoded with that encoding.
- The size check reads at most `max_file_bytes + 1` bytes with the cap enabled.
  The separate incremental hash pass inspects content under the credential
  inspection limit, even for files over the project cap.

The mine summary names the skipped files per reason. An exact `--include-ignored`
path overrides the size, minified, and Kubernetes Secret checks (never the binary
check). If a changed file is skipped for size, minification or binary content,
the miner removes its previous mined drawers and counts them as stale. Skipping a
Kubernetes Secret preserves its previous drawers. Incremental mining keeps
unchanged files without rechecking these content rules. After changing `max_file_bytes`, run
`mempalace-code mine <dir> --full` to recheck unchanged files against the new cap.

**Credential refusals during incremental mining.** If the miner cannot safely
read a file, it keeps the previous drawers and supported graph facts for that
source. A search can therefore return an older revision. Under `Copies kept`,
a refusal during comparison with the original appears as `credential-refused`.
A refusal at the final check appears as `changed-before-delete:credential-refused`.
If a comparison with another copy fails after a mismatch, the miner keeps the
copy and may report the earlier `content-differs` or `chunks-differ` reason.
Other files can still update.
If a shared declaration's original file disappears, the miner can use a
refused source's stored chunks to confirm the relationship only when they
reconstruct the indexed text and match its recorded hash.

Correct the unsafe input and rerun `mempalace-code mine <dir>` without
`--limit`. Check the summary again before relying on the indexed revision.
An unsafe graph write still stops the run.

Every `mempalace-code mine <dir>` that walks the whole project (no `--limit`) ends with a
stale-file sweep: it removes the drawers of files that were indexed before but are no
longer discovered, whether they were deleted, moved (including every file under a
deleted or renamed directory), replaced by a symlink or other non-regular node, or now
fall under an exclusion rule. The summary reports how many drawers and files it removed.
A plain incremental mine is enough to purge newly excluded files. `--full` runs the same
sweep and also re-chunks and re-embeds every remaining file. The sweep only touches
drawers that this project mined into its wing, and a run with `--limit` never sweeps.
Neither the sweep nor re-mining a changed file deletes manual (`mempalace_add_drawer`)
or diary drawers, even when their `source_file` names a mined file.
Records stored from the project-root `.tasks` and `.local` directories are not swept when
the default scan stops walking them; their unique reports, manual drawers and
knowledge-graph facts stay. Exact stored copies of project files below them are removed
only after the same exact-copy, recovery-backup and provenance checks as other copies.

A file's room is chosen in this order: the `.csproj` project that contains it (with
`dotnet_structure`), the outermost folder on its path that names a room or keyword (an
exact name before one that only contains it), its
file name, then the room whose name and keywords occur most often in its first 2,000
characters, else `general`. Names are compared as lowercase letter/digit tokens of any
script, so a folder room such as `моды` receives `моды/модуль.py`. A folder room (one `init`
describes as `Files from <dir>/`) receives only files inside a folder whose name equals the
room's name or one of its keywords, at any depth. It is not matched by file names, by folder
names that only contain it, or by the content count, so a root `README.md`, `pyproject.toml`
or `mempalace_notes.md` that names the package does not land in the package's folder room.
A tie in the content count (such as a `.sln` that lists several projects) goes to `general`.

An incremental mine also notices edits to `mempalace.yaml`: when the rooms or the
`architecture:` block change, unchanged files whose room changed are re-filed in their
new room and the architecture pass runs again. A release that changes the routing rules
above triggers the same re-filing on the next mine. `--dry-run` applies the same routing,
skip, and incremental rules as a real run and reports what it would file.

## Taxonomy Filter Validation

Every explicit `wing` and/or `room` filter — CLI `search`/`read`, the Python `search_memories()`/`code_search()`/`read_slice()` APIs, and the MCP `mempalace_search`/`mempalace_code_search`/`mempalace_file_context`/`mempalace_read`/`mempalace_explain_subsystem` tools — is validated against the palace taxonomy *before* any embedding or row retrieval happens. Validation is metadata-only (`count_by_pair("wing", "room")` on a read-only store) and never initializes the embedding model.

- **A valid empty result is still success.** If the requested wing/room scope exists in the taxonomy but the query has no matches, the response is a normal successful empty result (`results: []`, CLI exit status 0) — not an error.
- **An unknown taxonomy filter is different from a valid empty result.** If the supplied wing, room, or wing/room pair does not exist in the taxonomy, retrieval returns a structured validation error instead of running the query:
  - `unknown_wing` — the wing does not exist.
  - `unknown_room` — the room does not exist anywhere in the palace (rooms are validated globally when no wing is supplied).
  - `unknown_wing_room` — the wing and the room both exist individually, but not as that exact pair.

  Every error payload has the shape `{"error": <code>, "filter": <"wing"|"room"|"wing_room">, "value": <supplied value(s)>, "suggestions": [...]}`. The CLI prints the same information to stderr and exits with status 2.
- **Suggestions are bounded and advisory only.** Up to 3 close taxonomy identifiers are ranked by casefolded, punctuation-stripped similarity (so `sample_project` ranks `sample-project` highly), but a suggestion is never auto-selected or used to rewrite the request — the `value` in the error payload always matches exactly what was supplied.
- **Validation only runs against a readable, non-empty taxonomy.** A missing palace (nothing on disk yet), a palace whose taxonomy read fails, and a palace that has been initialized but has no wings or rooms mined yet all skip taxonomy validation rather than reporting every supplied filter as unknown — those cases fall through to each surface's existing no-palace/degraded-palace handling, and retrieval proceeds normally (a `--wing` typo against a freshly initialized, never-mined palace returns a valid empty result rather than a validation error).

### When a declared wing is unknown

A project declaration selects a destination for mining. It creates no rows.
`unknown_wing` establishes only that the supplied spelling was absent from
the responding store’s nonempty taxonomy. Keep the wing filter. Check the
original invocation for the project root and any wing override. Check the
mine summary for the selected wing and palace, and the run log for
configuration errors and completion.
Compare the client’s executable and launch configuration with the intended
installation. A running MCP process can retain its startup configuration
after a configuration edit.

With a known control path in that wing, compare the same one-line read on
the existing connection and a fresh client bound to the intended palace.

```sh
mempalace-code --palace "$PALACE" read "$CONTROL" --wing "$WING" --start 1 --end 1
```

If only the fresh client succeeds, check the original process and binding.
If both report an unknown wing, use the last ingestion record to distinguish
a rejected configuration, a different destination or a run that filed no
rows. Without that evidence the cause remains unknown. A suggested spelling
alone cannot establish project identity.

## Reading Stored Lines

`mempalace-code read <file> --start N --end N` and `mempalace_read` return lines from
stored chunks only — never from the live file. The file may be given as the stored
path from a search hit, a symlinked or `..`-containing spelling of it (resolved the
same way `mine` resolves project paths: a relative path against the working
directory, then symlinks), or a unique basename/path suffix;
`mempalace_file_context` resolves paths the same way and pages chunks with
`limit`/`offset`.

On `not_found`, the CLI and the optional read response `hint` give a clue.
No stored chunks matched that path in the requested scope. The index may
be stale. Live file presence, last indexing time and the cause are unknown.
The hint uses the lookup result alone. A later `filed_at` on another hit
may reflect a partial refresh or an unrelated project in the same wing.
A preserved file timestamp can hide a change. Neither date proves coverage.

Retry just that range with the exact absolute `source_file` from a hit
and the same wing and palace. If that succeeds, check the original spelling
and working directory. For `unknown_wing`, the path was never checked.
Follow [the wing checks](#when-a-declared-wing-is-unknown) above.

When a path contains `link/..`, resolution follows the link before walking
up a directory. A file next to the link cannot stand in for a missing target.
A shared suffix yields `ambiguous_source` unless an exact spelling wins.
A wing can contain several projects. A symlink can resolve to another
project’s stored path in that wing, so verify the returned `source_file`.

If the exact path still returns `not_found` or no hit supplies it, check that
path against the original project root, ancestor ignore rules, configured
exclusions and the mine summary. A limited or interrupted run can leave a
source unvisited.
A reported read failure needs a successful retry. An unchanged zero-chunk
entry can lack the original skip reason in later summaries. Stored lines
alone cannot establish current disk contents or explain an earlier omission.

- **Gaps are explicit.** Chunks are stored without the blank separator lines between
  them, so requested lines that no stored chunk covers are listed in `gaps` (the CLI
  prints a `…` marker) instead of being skipped silently. A gap before
  `first_indexed_line` is lines mining did not store, not blank separators.
- **The range is clamped.** `end` never goes past `last_indexed_line`; a `start`
  after it is `out_of_range` with that line number.
- **Some drawers have no lines.** Conversation drawers, and chunks the miner could
  not map to exact source lines, carry no line range: a file with only such drawers
  returns `no_line_metadata` (with `conversation: true` for transcripts). A partly
  mapped file reports `unplaced_chunks` on both a successful read and an
  `out_of_range` error, because the content after `last_indexed_line` may be stored
  in those chunks. Use search or `mempalace_file_context` for their text.
- **A palace read failure is not a missing file.** When the store itself cannot be
  read, `read` and `mempalace_file_context` return `store_error` with the storage
  error as `detail`; the CLI and MCP name `health` and `repair --rollback --dry-run`
  as the next step.

## Repeated searches over MCP

A local stdio server reuses its read-only palace handle and loads the embedding
model on the first vector query. Each search refreshes the table snapshot and
checks the recorded model and vector width. Filters and results are computed
again, so the next call can see another writer’s committed changes.

Replacing the table or switching to a write handle drops the search handle.
A failed refresh discards it too. If the model changes, restart the server
after checking that the palace and model are the ones you intended.
Maintenance and session exit release the handle. A search-only attachment
using `--search-owner` continues to use the shared owner exclusively.

## Where the Code Lives

- `mempalace_code/searcher.py` — high-level `search()`, `search_memories()`, and `code_search()` functions and the shared hit projection.
- `mempalace_code/reader.py` — stored-line reads behind `mempalace-code read` / `mempalace_read` and path resolution for `mempalace_file_context`.
- `mempalace_code/taxonomy_filters.py` — shared explicit wing/room validation contract used by every retrieval surface.
- `mempalace_code/storage.py` — `LanceStore.query()`, which owns the embedding model, the LanceDB handle, the filtered vector and literal candidate scans, and the deterministic project-file/symbol rerank; `distance_to_similarity()` is the one conversion from a returned distance to the reported cosine similarity.
- `mempalace_code/retrieval_rerank.py` — whole-query matching and promotion, plus deterministic overfetch/rerank for project-file and CamelCase symbol-intent queries.
- `mempalace_code/search_reranker.py` — optional hybrid token-overlap reranker used by `code_search(rerank="hybrid")` and the .NET benchmark comparison.
- `mempalace_code/mining/` — the project miner behind `mempalace-code mine`: `scanner.py` (file discovery and scan excludes), `chunkers.py` (smart chunking), `languages.py` (language detection), `symbols.py` (symbol extraction), `orchestrator.py` (the mine loop, batch embedding, and stale-file sweep), and `batching.py` (embedding batch size). `mempalace_code/miner.py` is only a compatibility shim that re-exports them.
- `mempalace_code/config.py` — `MempalaceConfig.scan_skip_dirs/files/globs` properties that expose app-level scan exclusion config.
