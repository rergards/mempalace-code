# mempalace-code — LLM Usage Rules

Usage rules for any MCP-capable LLM agent (Claude Code, Codex, Cursor, Gemini CLI, Windsurf, Continue.dev, Zed, Aider, …) using mempalace-code. **Installing the MCP server makes the tools available, but the assistant needs instructions to know *when* and *how* to use them.** The portable Agent Plugins 1.0 package bundles the supported concise skill for its four-tool `minimal` profile. This file remains the canonical full-profile reference for operators and reviewers.

> `mempalace_status` is an inventory response, not an operating protocol. Its current response includes one entry per wing and room, so do not invoke it automatically at session start. These rules define the protocol.

## How to use this file

This file is the sole canonical reference for the full usage-rules block below. The supported
automated instruction-loading path is the existing Agent Plugins 1.0 package:

```bash
mempalace-code agent-plugin path --json
```

A compatible client parses the JSON `path` field and loads that directory. Its bundled concise skill covers the portable
`minimal` profile and remains distinct from this full reference. Clients without Agent Plugins
1.0 support stop instruction setup; this document provides no manual or automated
instruction-file operation.

Appendices A–C remain reading material for this canonical document.

**Agent identity for diary:** set `MEMPALACE_AGENT_NAME` in the environment of the process that runs the MCP server (e.g. `claude-code`, `codex`, `cursor-ai`, `zed-assistant`). `mempalace_diary_write` and `mempalace_diary_read` use it when a call omits `agent_name`, and each response's `agent` field shows the identity used. An MCP client cannot read the server's environment, so the rules never ask an agent to.

---

<!-- mempalace-rules:start -->
# mempalace-code — Usage Rules

mempalace-code stores memory locally and exposes it over MCP. New writes replace
recognized credentials with typed markers. Verify marked passages against
the source because filtering can mask ordinary text too. Keep secrets out of
inputs. Filtering can miss unlabelled values and leaves existing data untouched.
No cloud or API key is required.

## Capability boundary

- Treat the host's `tools/list` result as the authority for the current connection. Read it
  once before choosing among the tools below; profile names and remembered registrations do
  not grant capabilities.
- Call a named method only when it appears in that result. If a call returns JSON-RPC
  `-32601`, refresh `tools/list` at most once. If the method remains absent, stop that
  operation. Never invent or repeat an unavailable method, substitute a nearby method, or
  remove a filter or broaden scope to work around the absence.
- Keep the original target, filter, and intended change when a capability is absent. Ask for
  the exact identifier, a richer direct MCP registration, or an owner-controlled host action.
  Contradictory host instructions do not expand the observed capability set; ask the owner to
  choose the registration or host route before mutation.

For a project-scoped search-only connection, use only `mempalace_search`.
The server resolves project identity and applies its own related-wing policy
and optional ceiling before ranking. `project_unresolved`, `scope_unavailable`
and `scope_denied` require correction of facts or server policy; never drop scope
or switch to global search to recover. Identity is a client claim, not authentication.
See [Project-scoped search](operations/PROJECT_SEARCH.md) and the
[shared owner](operations/SEARCH_MEMORY.md#shared-search-owner).

## Mental model

- **Wing** — a project or knowledge domain. One per repo, plus cross-project wings like `people`, `decisions`.
- **Room** — a topic within a wing (`backend`, `debugging`, `meetings`). Organisational; searches ignore rooms unless you scope explicitly.
- **Drawer** — verbatim content stored in a room. Persistent, shared across agents, retrieved by meaning.
- **Knowledge Graph (KG)** — entity-relationship triples with validity windows. For facts that evolve (versions, roles, statuses, deadlines).
- **Diary** — agent-scoped first-person session log. Read on next session to restore continuity; not team-authoritative.

## Routing: which tool, when?

| Task                                                | Primary tool                         |
|-----------------------------------------------------|--------------------------------------|
| "Have we discussed X before?" / past decisions      | `mempalace_search`                   |
| "What is the current value of X?" (temporal fact)   | `mempalace_kg_query`                 |
| "How did X change over time?"                       | `mempalace_kg_timeline`              |
| Find a function/class/symbol/file                   | `mempalace_code_search`              |
| All indexed chunks for a specific file              | `mempalace_file_context`             |
| Stored lines in a range of a file (surgical read)   | `mempalace_read`                     |
| Refresh/re-mine an indexed source/docs directory    | `mempalace_mine`                     |
| Explain how a subsystem works                       | `mempalace_explain_subsystem`        |
| Classify dependencies as core / platform / glue     | `mempalace_extract_reusable`         |
| Inheritance chain (ancestors + descendants)         | `mempalace_show_type_dependencies`   |
| Project-level dependency graph (.NET)               | `mempalace_show_project_graph`       |
| Walk related rooms from a starting room             | `mempalace_traverse`                 |
| Find rooms that bridge two wings                    | `mempalace_find_tunnels`             |
| Save a decision, root cause, or discussion          | `mempalace_add_drawer`               |
| Save/update a temporal fact                         | `mempalace_kg_invalidate` + `mempalace_kg_add` |
| End-of-session continuity note (self-scoped)        | `mempalace_diary_write`              |
| Resume prior session continuity                     | `mempalace_diary_read`               |
| Inspect palace inventory when explicitly requested  | `mempalace_status`                   |

Default to `mempalace_search` only when no more specific tool applies.

Use `mempalace_status` only for an explicit inventory or diagnostic request. It is not a mandatory bootstrap call, because its wing and room maps grow with the palace. Start a task with the specific search or KG query that answers the task instead.

## Search rules

Call `mempalace_search` **before substantial repo exploration** (reading many files, broad grepping, planning) when prior context could plausibly exist — new feature requests, bug investigations, questions about past decisions, people, timelines, or project history.

- Start with one focused search. Inspect the returned `text`, including the second hit.
  Look for a passage covering the subject and constraints of a prose question, even
  when the question itself is absent.
  Only promoted literals carry `literal_match`. Its absence alone never calls for another search.
  For `literal_evidence`, `not_checked` gives no literal signal. With
  `no_match_returned`, verify in the checkout before concluding absence.
  With `match_returned`, inspect the matched field.
- Verify each needed passage against the current source using its `source_file` and
  `line_range` when available. Check provenance, the requested revision and what any
  status words refer to. Exclude obsolete evidence for current claims. Stored reads
  alone cannot confirm freshness. Once the evidence answers the whole question,
  stop searching.
- Try one focused reformulation in the same scope only for missing or conflicting
  evidence, including empty results, an absent literal, an unrelated or obsolete hit,
  or a missing second source. Report unresolved gaps.
- Scope with `wing=<project_slug>` for project-local topics; omit for cross-cutting ones.
- On persistent miss, proceed with host tools and consider writing a drawer after the task so the next agent finds it.
- For entity-specific facts, also call `mempalace_kg_query`.
- Every `mempalace_search` and `mempalace_code_search` hit carries its drawer `id`. Cite it
  instead of re-filing the content; it is the `drawer_id` that `mempalace_delete_drawer` takes.
- Treat `unknown_wing`, `unknown_room`, and `unknown_wing_room` as filter errors.
  For `unknown_wing`, call `mempalace_list_wings` when exposed. For `unknown_room` or
  `unknown_wing_room`, call `mempalace_get_taxonomy` when exposed; otherwise use
  `mempalace_list_rooms` only when its supplied wing is already confirmed and the result can
  identify the intended room. An empty `mempalace_list_rooms` result validates neither a wing
  nor a room. Retry once only with the exact identifier confirmed by the returned taxonomy or
  enumeration, or by the owner. When the required discovery method is absent or cannot identify
  the intended identifier, retain the original filter and stop after asking for the exact
  identifier or a richer registration. Suggestions are advisory only; never silently drop a wing
  or room filter, invent an identifier, or broaden the search without owner intent.

Skip search for pure mechanical operations (run tests, format files, rename within one file).

## Code reading rules

- `mempalace_file_context` is paged: pass the returned `next_offset` as `offset` until it is
  `null`; `total` counts every chunk of the file.
- `mempalace_read` returns stored lines only, clamped to `last_indexed_line`, with `gaps` for
  uncovered lines. Its errors: `out_of_range` (start is past `last_indexed_line`; an
  `unplaced_chunks` count means later text sits in chunks without line ranges, so read it with
  search or `mempalace_file_context`), `no_line_metadata` (conversation drawers: use search),
  `store_error` (the palace could not be read: follow its `hint`), plus `not_found`,
  `ambiguous_source`, and `invalid_range`. There is no `stale_pointer` error.

## Index freshness rules

MCP search only sees indexed content. If a source/docs directory is missing or stale and the tool exists, use `mempalace_mine(directory=...)` to refresh it before relying on search. For conversation/log exports, use the CLI path (`mempalace-code mine <dir> --mode convos`) or ask the human to run it; `mempalace_mine` is project-source re-mining only.

For large monorepos, prefer the highest-ROI initialized subdirectory first when the human wants a trial. Do not assume unsupported extensions are indexed: normal scans skip file types outside the miner catalog unless an exact file path is force-included.

Project-root `.tasks` and `.local` directories are not indexed by default; same-named directories deeper in the project are. Records filed from them earlier stay searchable. New content there becomes searchable only after a mine with an explicit `--include-ignored` path.

## Existing memory systems

If the repo already has curated memory docs (`MEMORY.md`, project notes, hand-written summaries), do not mirror them wholesale into drawers. Use stores by job:
- KG = temporal facts that need exact lookup, current-state filtering, or history.
- Drawers = verbatim source material, decisions, root causes, and discussion excerpts.
- Diary = this agent's own continuity notes.
- Curated docs = compressed narrative, rationale, and human-maintained summaries.

Do not turn a carefully compressed memory file into drawer content unless the human explicitly asks. Prefer adding precise KG triples for facts that drift and drawers for original verbatim evidence.

## Knowledge Graph rules

Use the KG for facts that **change over time** or need **exact-match lookup** — version numbers, stack choices, ownership, statuses, deadlines.

`mempalace_kg_query` without `as_of` returns historical, current, and future
facts with an explicit `current` output field. For present state, filter the
returned facts where `current` is `true`; never send `current` as an input
argument. Pass `as_of` when the question names another date.

Entity names ignore case and surrounding whitespace. Distinct names can share
an existing legacy identifier; for example, `O'Brien` and `OBrien`. A collision
returns `InvalidArgumentError` (`-32602` over MCP) before the KG operation changes
facts. Read the stored display name in the error. Use it only after confirming
that it identifies the intended entity; otherwise choose a distinct entity name.
Do not remove punctuation to force a retry or invalidate another entity's facts.
Existing identifiers are retained, and old ambiguous data is not rewritten.

Update protocol: `mempalace_kg_query` → select the intended returned triple
whose `current` field is `true` → `mempalace_kg_invalidate` with its exact stored
subject, predicate, and object (omit `ended` to retire it now; a date is an
inclusive end-of-day bound, so for a change effective on date D pass the day
before D or omit it) → check `success` is `true`, else reconcile with the
returned `current_objects` → `mempalace_kg_add` (new triple, validity window) and
check its `other_current` list is empty. Never leave two current triples for the
same `(subject, predicate)`.

Bad for KG: code patterns, debugging notes, prose — those belong in a drawer.

## Drawer rules

Write a drawer after:
- A significant decision or architectural discussion — include reasoning and rejected alternatives.
- Debugging a hard problem — capture the root cause, not the symptom.
- Durable context about people, timelines, or project goals.
- Significant session wrap-up others might need.

**Before filing substantial new prose, call `mempalace_check_duplicate` with the intended
content and wing.** `is_duplicate` and `same_facts` identify identical text already in that
scope. Similar `matches` are advisory: a negation, changed condition or another project's
fact can be distinct. Check the original drawer before deciding what to store. If your
content adds a fact, file the new fact and cite the existing drawer id; replacing wrong
content follows the Corrections rules below. `mempalace_add_drawer` refuses identical text
already in the same wing (`reason: duplicate`): report the returned ids and do not reword
content to pass the check.

Content rules: store verbatim; one topic per drawer; keep it ≤ ~60 lines; reference file paths and issue/PR IDs rather than pasting large blobs.

## Wing & room conventions

| Wing              | Use for                                              |
|-------------------|------------------------------------------------------|
| `<project_slug>`  | Project-specific knowledge. One wing per repo.       |
| `people`          | Facts about collaborators and stakeholders.          |
| `decisions`       | Cross-project architectural or process decisions.    |

When exposed, call `mempalace_list_wings` / `mempalace_list_rooms` before proposing new
names. When neither is exposed, retain the supplied wing and room and ask for exact existing
identifiers or a richer registration. Reuse existing rooms (`backend`, `frontend`,
`architecture`, `debugging`, `meetings`, `infrastructure`, `general`) unless a genuinely new
topic warrants a new one.

Wing and room names are case-sensitive identifiers. `mempalace_add_drawer` trims surrounding
whitespace, rejects `/`, `\` and control characters with `-32602`, and refuses a new name that
differs from an existing wing or room only by case, spacing, or punctuation other than `+` and
`#` (`similar_wing_exists` / `similar_room_exists` with the existing name in `suggestions`).
`mempalace-code diary write --wing` applies the same wing rule and exits 2. Retry once with the
exact suggested name when it is the same place; otherwise ask.

## Diary rules

`mempalace_diary_write` creates an agent-scoped first-person session record.

- Omit `agent_name` when the server sets `MEMPALACE_AGENT_NAME`; the response's `agent` field confirms the identity. Otherwise pass your own stable identity. Do not guess, do not use another agent's identity.
- Identity ignores case and treats spaces, hyphens, and underscores alike (`Claude Code` = `claude-code`). `mempalace_diary_read` returns that agent's entries from every wing, including CLI `diary write --wing` entries.
- Write once at end of a meaningful session — not per message.
- Content: what was attempted, what shipped, what remains, where you left off.
- Read with `mempalace_diary_read` at session start when continuity matters.

Diary ≠ drawer. Diary is for the same agent's next run; drawer is for the team.

## Never

- Never fabricate a tool call or invent tool names. If the tool is not in your MCP tool list, it is not available — fall back to host tools.
- Never store secrets, tokens, credentials, private keys, or PII (home addresses, phone numbers, government IDs) in drawers or the KG. Collaborator context (name, role, team, preferences, working relationships) in the `people` wing is fine — that is the wing's purpose.
- Never summarise or compress drawer content; store verbatim.
- Never create a new wing when an existing one fits.
- Never leave two live KG triples for the same `(subject, predicate)`.
- Never call `mempalace_delete_drawer` or `mempalace_delete_wing` unless the method is exposed
  and the owner intends to correct content that is *wrong*. Evolved facts get an available
  additive write / a KG invalidate-and-add, not a delete.
- Never treat diary entries as team-authoritative memory. They are agent-scoped context, not a source of truth.
- Never infer absence from a search miss. The cause can be unknown. Keep the same scope and check the source revision.

## Malformed input recovery

A rejected call is bounded, not fatal. `-32602` names exactly what was wrong with the
arguments — not an object, undeclared name, type mismatch, a missing or blank required one, a
number outside the schema's `minimum`/`maximum`, text with an unpaired surrogate escape, or a
value the tool cannot use (a malformed date, an inverted validity window, a path-like wing).
Correct the named arguments and retry the same exposed tool once. A line that is not valid
UTF-8 JSON returns `-32700` with a null id. A message without an `id` is a notification: it gets no reply and never runs a tool. For
an unknown method (`-32601`), refresh `tools/list` at most once and stop that operation if the
method remains absent. A result with `isError: true` is a tool-level failure described in its
payload (for example `unknown_wing` or `reason: duplicate`); follow the rules for that error.
`-32000` is an internal server fault, not an argument problem: do not retry it more than once;
report it. Do not restart the server, invent or repeat the method, choose a nearby tool, remove
a filter, or broaden scope after a rejected call.

## Direct CLI recovery

After `mempalace-code diary write` reports `Diary entry stored.`, it prints stable `ID`, `Wing`,
`Room`, and `Topic` poststate plus a bounded `Verify before retry` search command. If that output is
retained after an ambiguous result, run the printed search (it prints JSON hits) before considering a
retry. An exact hit means success — a hit whose `id` equals the printed `ID`, not merely similar
text; do not repeat the write. If the response or printed command is unavailable, do not
retry; inspect recent same-agent entries with exposed `mempalace_diary_read`, or stop for owner
reconciliation. The direct diary command has no stable deduplication identity, so do not invent a
retry.

`update apply`, `update scheduler install`, and `update scheduler remove` require `--yes`. Without
it, the command exits 2 before mutation and emits the guarded recovery path as `Recovery: <command>`
in human mode or `recovery_command` in the single JSON object on stdout. Review the current scope,
target, and mutation authority before using the exact emitted command. Do not add flags, change the
action, or invent a nearby retry.

## Backup configuration and recovery

Backup operations use the direct CLI; the minimal memory profile exposes no backup
tool. Follow [BACKUP_RESTORE.md](BACKUP_RESTORE.md#choosing-the-managed-backup-directory)
when the owner requests backup configuration or recovery. `backup_dir` selects a root
with a separate managed child for each palace; `MEMPALACE_BACKUP_DIR` takes precedence.
Use an absolute path for services and scheduled jobs. Preserve existing configuration
keys and inspect `mempalace-code backup list --json` to confirm archive paths.

Changing the setting moves or deletes no existing archives. An invalid or inaccessible
configured path fails; retain the requested destination and report the error. Do not
unset it, change mounts, or add `--out` as an unapproved recovery. An owner-selected
`--out` destination bypasses managed rotation. Backup permission does not authorize
archive deletion, restore over an existing palace, or service changes. Use the inspected
restore procedure in the linked guide within the current authority.

## Ambiguous Write Outcome

On timeout, lost response, restart, or context loss after calling `mempalace_add_drawer`, `mempalace_kg_add`, `mempalace_kg_invalidate`, or `mempalace_diary_write`, do not immediately repeat the write. Reconcile observable poststate before any retry.

**Protocol — apply to drawer, KG, and diary writes:**
1. Search or query the current state using distinctive content and stable identity fields (`mempalace_search`, `mempalace_kg_query`, `mempalace_diary_read`).
2. If the exact result already exists: report success — do not rerun the successful mutation.
3. If an equivalent or contradictory state exists: stop and ask the owner before proceeding.
4. Retry at most once, and only when absence is proven AND the write tool supports reuse of the same stable deduplication identity. Where the tool has no such identity, stop and ask the owner; do not claim two search phrasings make an unsupported write idempotent.

## Corrections (no update tool)

Preserve the intended correction and first identify the exact target with an exposed read or
search method. To correct *wrong* drawer content, use `mempalace_search` →
`mempalace_delete_drawer` with the confirmed ID → `mempalace_add_drawer` with the fix only
when all three methods are exposed. If deletion or the replacement write is absent, stop;
request a richer direct MCP registration or an owner-controlled host action. Do not add a
competing drawer as a substitute for removing wrong content. Before retrying either step after an
ambiguous outcome, reconcile observable poststate; do not rerun the successful mutation. Do not
reorder delete/add correction steps. For *evolved* facts, use an available additive write and let
history stand; track current state in the KG only when its query, invalidate, and add methods are
exposed.
<!-- mempalace-rules:end -->

---

## Profile-specific routing

The MCP server can be started with a named tool profile to reduce prompt/tool-surface cost
(see [README — MCP tool profiles](../README.md#mcp-server--29-tools) and GitHub issue #6).
Each profile exposes a subset of the 29 tools. Use only the tools listed in the active profile;
all others will return a "not enabled" error if called.

The current `tools/list` response is authoritative. After `-32601`, refresh it at most once;
if the method remains absent, retain the original target and filters and stop that operation.

<!-- mcp-profile:minimal start -->
### Profile: minimal

Active tools: `mempalace_status`, `mempalace_search`, `mempalace_check_duplicate`, `mempalace_add_drawer`.

| Task | Tool |
|------|------|
| Palace overview when explicitly requested | `mempalace_status` |
| Semantic search | `mempalace_search` |
| Duplicate check before filing | `mempalace_check_duplicate` |
| Save a decision or note | `mempalace_add_drawer` |

The `minimal` profile is ideal for agents that only need to search and write notes. It does not
include KG, code search, diary, or graph navigation tools.
Correction/removal and taxonomy discovery require a richer registration or an
owner-controlled host action. Preserve the intended correction and any wing or room filter;
do not create a competing note, invent an identifier, or broaden a search as a substitute.
<!-- mcp-profile:minimal end -->

<!-- mcp-profile:kg start -->
### Profile: kg

Active tools: `mempalace_status`, `mempalace_search`, `mempalace_check_duplicate`,
`mempalace_add_drawer`, `mempalace_kg_query`, `mempalace_kg_add`,
`mempalace_kg_invalidate`, `mempalace_kg_timeline`.

| Task | Tool |
|------|------|
| Palace overview when explicitly requested | `mempalace_status` |
| Semantic search | `mempalace_search` |
| Duplicate check before filing | `mempalace_check_duplicate` |
| Save a decision or note | `mempalace_add_drawer` |
| Query an entity's temporal facts; filter returned facts by the `current` output field for present state | `mempalace_kg_query` |
| Add a temporal fact | `mempalace_kg_add` |
| Retire an outdated fact | `mempalace_kg_invalidate` |
| See how facts changed over time | `mempalace_kg_timeline` |

The `kg` profile is a superset of `minimal` with the four core KG tools added. Suitable when
tracking evolving facts (versions, assignments, deadlines) alongside drawer notes.
<!-- mcp-profile:kg end -->

<!-- mcp-profile:code start -->
### Profile: code

Active tools: `mempalace_status`, `mempalace_code_search`, `mempalace_file_context`,
`mempalace_read`, `mempalace_find_implementations`, `mempalace_find_references`,
`mempalace_show_project_graph`, `mempalace_show_type_dependencies`,
`mempalace_explain_subsystem`, `mempalace_extract_reusable`, `mempalace_mine`.

| Task | Tool |
|------|------|
| Palace overview when explicitly requested | `mempalace_status` |
| Find a function/class/symbol | `mempalace_code_search` |
| All indexed chunks for a file | `mempalace_file_context` |
| Stored lines in a range of a file | `mempalace_read` |
| Find types implementing an interface | `mempalace_find_implementations` |
| Find all usages of a type | `mempalace_find_references` |
| Project dependency graph (.NET) | `mempalace_show_project_graph` |
| Inheritance/implementation chain | `mempalace_show_type_dependencies` |
| Explain how a subsystem works | `mempalace_explain_subsystem` |
| Classify deps as core/platform/glue | `mempalace_extract_reusable` |
| Re-mine a project directory | `mempalace_mine` |

The `code` profile omits drawer-write (`add_drawer`, `delete_drawer`, `delete_wing`) and diary
tools but retains `mempalace_mine` for on-demand index refresh. Use it for code archaeology
and architecture review.
<!-- mcp-profile:code end -->

<!-- mcp-profile:notes start -->
### Profile: notes

Active tools: `mempalace_status`, `mempalace_search`, `mempalace_add_drawer`,
`mempalace_check_duplicate`, `mempalace_list_wings`, `mempalace_list_rooms`,
`mempalace_get_taxonomy`, `mempalace_traverse`, `mempalace_find_tunnels`,
`mempalace_graph_stats`, `mempalace_diary_write`, `mempalace_diary_read`.

| Task | Tool |
|------|------|
| Palace overview when explicitly requested | `mempalace_status` |
| Semantic search | `mempalace_search` |
| Save a decision or note | `mempalace_add_drawer` |
| Duplicate check before filing | `mempalace_check_duplicate` |
| List all wings | `mempalace_list_wings` |
| List rooms in a wing | `mempalace_list_rooms` |
| Full wing/room taxonomy | `mempalace_get_taxonomy` |
| Walk the palace graph | `mempalace_traverse` |
| Find cross-wing connections | `mempalace_find_tunnels` |
| Graph connectivity overview | `mempalace_graph_stats` |
| Write a session diary entry | `mempalace_diary_write` |
| Read recent diary entries | `mempalace_diary_read` |

The `notes` profile is for agents focused on knowledge management — recording decisions,
navigating the graph, and maintaining session continuity via diary — without code-search
or KG mutation tools.
<!-- mcp-profile:notes end -->

---

# Appendix A — Drawer template (recommended)

```
# <topic in one line>

**Context:** who was involved, when, what triggered this.
**Decision / finding:** one or two sentences, direct.
**Why:** reasoning, tradeoffs, rejected alternatives.
**Impact:** what this changes going forward, who is affected.
**References:** file paths, PRs, issue IDs, related drawers.
```

The template is a recommendation, not a schema. Skip sections that do not apply. Keep total length ≤ ~60 lines; reference files rather than pasting them.

# Appendix B — Query craft

- Prefer **declarative phrasing**: `"why we chose Postgres over MySQL"` beats `"postgres mysql decision"`.
- Use proper-noun spellings verbatim — project slugs, code names, library names.
- `mempalace_search` is meaning-based; exact substrings are not guaranteed to match.
- `mempalace_code_search` is symbol-aware; prefer it for function/class/file lookups.
- Scope with `wing=` when you know the topic is project-local; leave it off for cross-cutting concerns (people, decisions, general conventions).
- If two phrasings return nothing, consider that the palace may not have been taught this yet — that is a signal to *write* after the task completes.

# Appendix C — Maintenance

- Do not call `mempalace_status` automatically at session start. Its current inventory response expands with the palace taxonomy. Start with the task-specific search or KG query; when host-shell access is allowed, use `mempalace-code status --summary` for bounded drawer/wing/room-pair and storage metrics, or `mempalace-code health --json` for a compact integrity check.
- `mempalace_check_duplicate` before filing substantial new prose.
- Prefer additive corrections over destructive ones: new drawers preserve history; deletions erase it.
- For corrections, follow the managed block's capability-aware protocol. Preserve the target
  and intended change when deletion or replacement is absent; use a richer registration or
  owner-controlled host action rather than creating a competing record.
- For .NET/TypeScript/Kotlin/Java code graphs that rely on pre-mined symbol data, check that the wing has been mined with the relevant language before calling `mempalace_find_implementations`, `mempalace_find_references`, `mempalace_show_project_graph`, `mempalace_show_type_dependencies`, or `mempalace_extract_reusable`. Empty results from these often mean "not mined," not "no matches."
