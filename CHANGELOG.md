# Changelog

## Unreleased

## v1.18.3 — 2026-12-27

### Fixed

- Index ordinary descriptions of token availability without changing the text.
- Preserve escaped line endings when replacing assigned values with typed
  markers in quoted examples. Previously skipped files can be retried
  without editing the source.

## v1.18.2 — 2026-12-25

### Fixed

- Keep watcher startup and incremental mining running when a previously
  indexed file can no longer be verified during graph cleanup. Existing
  drawers remain available and unrelated files continue to update.
- Retry shared relationships after their supporting source becomes readable
  again, including when a file-only scan has already indexed the correction.
  Preserve later edits to the graph and retain pending retries if the mining
  configuration cannot be read.

## v1.18.1 — 2026-12-22

### Fixed

- Protect the full value of recognized credentials in URL queries and
  quoted configuration entries, including decoded copies in the same
  record. Ambiguous writes can be refused. Preserve ordinary Rust type
  paths and parameter declarations. Existing drawers are unchanged.
- Index Rust declarations with their attributes and handle const generics
  in both parser modes. A normal incremental mine refreshes older Rust
  chunks. Use `mempalace_code_search` with `language="rust"` to find them.
- Keep project mining and watcher startup running when credential protection
  refuses a second read of a generated copy or its original. The miner keeps
  the affected drawers and supported graph facts, skips the unsafe input and
  processes unrelated files. After correcting the file, run
  `mempalace-code mine <dir>` to retry.
- Preserve shared relationships when one source disappears and another is
  refused during incremental mining. The miner verifies the remaining
  source's previously indexed text before using it as evidence.

### Changed

- Update seven Go dependencies used to build Gitleaks (Dependabot #39).
  The scanner stays at v8.30.1.
- The dependency audit retains four findings for specific versions of
  Pillow, Docutils and Transformers. The [usage exceptions](https://github.com/rergards/mempalace-code/blob/v1.18.1/docs/quality/acceptance/v1.18.1.md#dependency-findings)
  expire on 2027-01-05. They cover MemPalace text processing and packaging.
  They do not cover running `transformers serve` separately.

## v1.18.0 — 2026-12-15

### Added

- Search can promote up to two distinct in-scope sources for a whole identifier,
  path, diagnostic or quoted phrase. Promoted hits carry `literal_match`.
  Unquoted prose still uses semantic search. No re-indexing is required.
- Successful CLI, Python and MCP searches now include `literal_evidence`.
  `match_returned` identifies a result set with a promoted match,
  `no_match_returned` means the check ran without returning one, and
  `not_checked` gives no literal signal. These describe the returned hits only.
- Add a frozen source retrieval evaluation with separate development and holdout
  cases, CLI and stdio baselines, and a load benchmark for shared search owners.

### Changed

- Reuse the validated read handle and model across searches in one stdio MCP
  process. Searches refresh the committed table view and require a restart on
  a model change. Dedicated search handles size the inference pool to the
  available CPUs, up to eight threads.
- Update the search guide, agent rules and packaged skill to explain near-name
  matches and stale passages. Check the current source and reformulate in the
  same scope only when evidence is missing or conflicting.
- Protect new memory writes with a shared local credential policy. Recognized secret
  values become typed markers with existing source provenance when reliable; unsafe
  values or identities are refused. Project/watcher and conversation mining, drawers,
  diaries, KG facts, JSONL imports and direct supported writes apply the same policy.
  Ambiguous typed password defaults and their exact copies can be masked.
  Sharing a type annotation alone no longer masks unrelated defaults.
  Existing palace data, historical versions and backup/restore remain unchanged.
- Update 15 Go dependencies used to build the release scanner (Dependabot #38).
  Gitleaks stays at v8.30.1.

### Fixed

- Refuse ambiguous YAML keys and multiline values in the POSIX project collector,
  preventing project wings and .NET normalization from differing from mining,
  while accepting column-zero room lists and quotes within plain text.
- Resolve stored reads through symlinked parent directories using the physical
  target when the literal path is absent. Read misses now suggest checks for
  scope and indexing without assuming the source is stale.
- Preserve architecture facts for unavailable or refused sources during partial
  mining and reconcile them on a complete scan. Detect changed speaker boundaries
  when re-mining conversations even if the rendered text is identical.
- Restore original file bytes and permissions after failed initialization or
  onboarding. Keep the newest healthy table version eligible for repair.
- Check the restored console after a package rollback. On failed systemd user
  timer removal, restore the original units and verify the prior enabled and
  active states separately.
- Run the Wing migration runtime probe on a disposable project copy for
  full-copy, trial and live modes.
- Verify staged Wing snapshots before moving current data. New migrations can retry
  interrupted copies and recover after verified Lance compaction, destination updates
  or deletions during activation. Unexplained changes stop recovery and preserve evidence.
- Keep Wing maintenance active when recovery is interrupted or activation proof is
  missing. Allow verified pruning of old Lance versions without a new commit.
- Use the configured palace for manual and scheduled updates. Verify the
  watcher against that palace before stopping it. An up-to-date scheduled
  check still exits without opening the palace.
- Add ingestion coverage checks and measure Linux FastEmbed peak memory from
  process exec so the test excludes the parent test runner's earlier peak.
- Keep the code intelligence demo reproducible by using synthetic sources that
  the write policy preserves verbatim.

## v1.17.0 — 2026-12-10

### Added

- Opt-in shared search owner: one retained embedding model and read-only palace
  handle serve thin search-only stdio attachments over a protected local socket,
  with bounded queues, explicit unavailable errors and no private-model fallback.
- Opt-in project-scoped search-only MCP sessions, enforced by the shared owner
  and per-process server before ranking, with server-declared related wings,
  an optional allowed-wing ceiling and bounded client project identity facts.

### Fixed

- Read every workflow-run page during release admission and status checks, with
  bounded pagination and fail-closed checks for incomplete or changing inventories.
- Require filelock 4.3.0 or newer; 4.2.x carries published advisories (issue #36).
- Report a filter on an unknown column as rejected caller input instead of a
  degraded palace with LanceDB 0.42 and newer.
- Update the pinned `actions/setup-go` to v7.1.0 and the bundled gitleaks build
  dependencies, including `golang.org/x/net` (ported from Dependabot PRs #33 and #35).
- Run the Claude Code save and precompact hooks' Python helpers in isolated mode
  (`python3 -I`), so a module planted in the session's working directory cannot be
  imported by them.
- Use bounded scalar project identity v2 instead of parsing client YAML in
  shared search workers; refuse legacy v1 identities. Preserve locally selected
  mining names verbatim, including Unicode code points. The POSIX collector
  refuses indented/ambiguous YAML and supports missing-wing origin/folder fallback.

## v1.16.5 — 2026-11-25

### Changed

- Refresh the scanner's Go build dependencies, including gRPC 1.85.0,
  go-jose 4.1.9 and Protobuf 1.36.12. Keep the scanner at version 8.30.1.

### Fixed

- Retain the scanner's audited security dependencies during Go module maintenance
  and reject noncanonical tool requirements and checksums in CI.

## v1.16.4 — 2026-11-24

### Fixed

- Bound canonical FastEmbed inference batches independently of storage batches
  to reduce retained memory after large indexing operations. Preserve the model,
  tokenization, vector normalization and result order.
- Label stored L1 wake-up context as untrusted reference data, retain explicit
  boundaries and bound metadata display without modifying stored records.
- Bound repeated `**` matching in Git ignore rules with iterative matching while
  preserving existing prefix and directory semantics.

### Security

- Require OpenTelemetry API 1.45.2 to address quadratic-time traceparent parsing
  (GHSA-mf5v-w3w3-f6cg), and lock dnspython 2.9.2 to address excessive memory
  and CPU use (GHSA-vvf4-9x63-8xvv).
- Update the release scanner dependency go-jose to v4.1.7 and preserve all five
  enforced security floors.
- Build the release scanner with Go 1.27.4 and require OpenTelemetry Go 1.47.0
  to cover GO-2026-6859, GO-2026-6974 and GO-2026-6975. Retain Gitleaks v8.30.1
  and the other audited security floors.

## v1.16.3 — 2026-11-02

### Fixed

- Bound retention verification scratch space using validated expanded archive
  sizes and avoid a second copy of extracted Lance data. Keep complete restore
  validation and preserve recovery points when space is insufficient.
- Preserve foreign replacement directories when a failed retention restore
  encounters reused filesystem inode numbers.
- Accept padded macOS process timestamps and wait for launchd unload within the
  existing command budget while preserving watcher write fences.
- Reconcile exact stored snapshots from retired project technical directories,
  retaining distinct snapshots, alias targets, and knowledge graph provenance
  behind the existing backup and deletion guards.
- Stage restores for new destinations beneath their nearest existing parent so
  extraction uses the destination filesystem. Preserve occupied-target refusals
  and knowledge graph state.
- Isolate pytest sessions from inherited MemPalace configuration before package
  imports. Preserve test harness controls, explicit test overrides, and the
  original environment after session teardown.

### Security

- Update the scanner dependency graph while retaining audited minimum versions.
  Reject missing or lowered security constraints through the existing scanner
  guard before tool invocation.
- Update pinned Python setup actions to v7.1.0.

## v1.16.2 — 2026-10-31

### Security

- Lock release-tool pyasn1 to 0.6.5 to fix four ASN.1 decoding
  denial-of-service advisories.
- Pin the PyPI publishing action to v1.14.3, removing revoked emSign trust
  roots and checking runtime dependency hashes (GHSA-5xjx-3w67-w9x9).
- Require FastEmbed 0.9.1 or newer within the 0.9 series and Pillow 13, retain
  the OpenTelemetry API 1.45.1 minimum, and lock dnspython 2.9.0. Retire the
  obsolete Pillow and OpenTelemetry exceptions; strict dependency audits
  require patched packages without a temporary waiver.

### Fixed

- Serialize POSIX palace writers across HOME directories with a stable sibling
  anchor while retaining same-HOME compatibility and parallel snapshot reads.
  Require the anchor parent and refuse unsafe anchor shapes.
- Reduce backup-retention verification disk use by releasing each verified scratch
  copy before restoring the next recovery point. Both full restore checks remain
  required before archives expire.
- Stop admitting watcher mining and maintenance work after a shutdown request.
- Preserve active palace and knowledge-graph writes when stopping managed
  watchers. Refuse ambiguous actor or lock ownership.
- Hold updater write fences until the stopped watcher has exited, including
  failed or interrupted stop attempts.

## v1.16.1 — 2026-10-24

### Security

- Require `filelock>=4.2.1` and lock 4.2.4 to address three lock-file
  advisories. Require `setuptools>=84.1.0` in the existing `custom-models`
  extra and lock 84.2.1 to fix GHSA-xmj3-9gf7-h52w without adding a
  default-install dependency.
- Retain 41 Pillow 12.3.0 dependency findings under an explicitly accepted
  temporary exception, expiring 2026-11-05. Reviewed canonical MiniLM text
  inference does not call the affected image/PDF APIs. Arbitrary custom models
  are outside that conclusion. See `docs/DEPENDENCY_UPGRADE_GATE.md`; the Pillow
  vulnerabilities remain present and are not described as fixed.
- Require OpenTelemetry API 1.45.1 or newer and refresh its lock pin, fixing
  GHSA-xcq7-p3pf-p88h in trace-metadata parsing. Ordinary upgrades replace an
  older compatible API; conflicting old pins are refused.

- Require `certifi>=2026.10.19` and refresh its lock pin to remove compromised
  emSign trust roots (GHSA-6q48-6c7w-9gw2). Existing installations must update
  the certificate bundle when upgrading.
- Refresh locked Certifi to 2026.10.23 and release-tool Sigstore to 4.5.1;
  remove Sigstore's unused PyOpenSSL dependency. The exact lock transition
  reuses the existing temporary risk disposition through a hash-bound upgrade
  report, with unchanged advisory scope and expiry.
- Refresh locked cryptography to 50.0.2, whose wheels contain OpenSSL 4.0.3,
  and update the existing scanner build toolchain to Go 1.27.3 for its checksum
  verification and certificate distrust fixes.

- Update the locked `fsspec` dependency to 2026.6.0, which fixes
  GHSA-27vj-qcqg-25rc in reference filesystem template handling.

- Require patched MCP SDK releases in the supported `>=2.2,<3` range and
  declare `fsspec>=2026.6.0` so an existing vulnerable installation cannot satisfy
  the new package.

### Fixed

- Classify dependency-audit setup failures with a bounded reason and exit code.
  Keep failed installs blocking and omit raw subprocess output from reports.
- Refuse distinct knowledge-graph names that collide under legacy identifiers.
  Atomic writer, import and legacy-adoption checks preserve existing facts;
  snapshot-consistent reads refuse ambiguous names. Existing identifiers, schema
  and case-insensitive name lookup remain compatible.
- Coordinate macOS watchers in their verified launchd account domains, including
  background user agents, and refuse ambiguous domain ownership before updating.
- Prevent recursive ingestion of nested checkouts and verified project copies.
  Normal mining reconciles proven redundant generated chunks while retaining
  unique and ambiguous originals, manual drawers, rejected-decision evidence,
  knowledge-graph facts and source provenance.
- Keep automatic physical maintenance behind the existing healthy-backup,
  reader and optimization guards. Interrupted maintenance can retry on an
  unchanged mine; ordinary later writes avoid repeated full recovery archives.
- Use exact full-text checks for automatic duplicate refusal within the selected
  scope. Opposite statements, changed conditions and cross-wing identical text
  remain available through MCP and JSONL import.
- Refuse degraded forensic archives as automatic pre-watch recovery points.
- Reduce compression work while creating lossless gzip recovery archives under
  the palace write lease.
- Preserve prior Lance and knowledge-graph state when force restore receives a
  catchable interruption during publication or verification. If another owner
  blocks rollback, retain the originals at the reported recovery paths.
- Resolve installed aliases through the canonical launcher under a conflicting
  command search path, and align packaged memory instructions with live tools.

### Changed

- Healthy scheduled, pre-watch and pre-optimize backups share one automatic
  retention pool, defaulting to two recovery points. Existing write maintenance
  reconciles qualified archives even when optimization is disabled or mining is
  unchanged. Two retained snapshots must restore successfully before expiry;
  explicit keep-all, manual, explicit-output, degraded and ambiguous legacy
  archives are preserved.
- Release preparation checks all open pull requests and issues, resolves confirmed
  release blockers, and records a disposition before candidate qualification.

## v1.16.0 — 2026-10-05

### Added

- Configure `backup_dir` independently of the palace location, with the existing
  environment override mechanism. Manual, scheduled, pre-watch and pre-optimize
  backups share the selected managed directory for creation, listing and rotation.
  Each palace has an isolated directory under the selected root.

### Fixed

- Measure managed backup storage in the selected directory and check available
  space on the archive destination. Invalid or inaccessible configured paths fail
  without falling back. Existing archives stay in place, and explicit `--out`
  keeps its rotation bypass and priority.
- Release acceptance now executes every enabled MCP tool in every profile, checks
  both protocol handshakes, and discovers all delegated migration actions. Help
  and parser guidance do not count as functional execution.
- Release socket fixtures use a short owned path on platforms with limited Unix
  socket path lengths, with checked cleanup and explicit unsupported-platform handling.

## v1.15.1 — 2026-10-04

Includes the v1.15.0 changes and the corrections below.

### Security

- Refresh the transitive lock pins to PyJWT 2.15.0 and urllib3 2.8.0, closing
  published authentication, TLS and denial-of-service advisories. The complete
  current audit checks all 152 external locked packages without exceptions.

### Fixed

- Govern the synthetic Kubernetes Secret fixture in immutable release-candidate
  history with one exact Gitleaks fingerprint so full-history release scanning
  can retain that history and continue detecting other secrets.

## v1.15.0 — 2026-09-26

Maintenance release from a full repository and documentation audit. Search scores
now use the true cosine scale, every surface uses the selected palace's knowledge
graph, and several data-loss, hook, and documentation defects are fixed.

### Upgrade notes

- Search scores change scale; result order does not. An old score `s` corresponds
  to `(s + 1) / 2`. Recalibrate any script or prompt that filters on a fixed score.
- CLI commands run without `--palace` now read and write the configured palace's
  `<palace>/knowledge_graph.sqlite3`. Facts that only the legacy global
  `~/.mempalace/knowledge_graph.sqlite3` holds are copied in once (see Changed).
  If you plan to rebuild a palace from a JSONL export, take that export after
  upgrading.

### Security

- Raised the optional `[custom-models]` minimum to sentence-transformers 5.6.0
  to exclude CVE-2026-68770. Default FastEmbed installations are unchanged.
- Refreshed `uv.lock` past published advisories: anyio 4.15.1, httpx2/httpcore2
  2.13.0, starlette 1.6.0 and click 8.5.0 (runtime, via `mcp`), and transformers
  5.15.1, torch 2.14.0 and setuptools 84.0.0 (`[custom-models]`), with a passing
  dependency-upgrade gate report.
- The scheduled Dependency Audit now checks every package pinned in `uv.lock`,
  direct and transitive, against OSV, and fails closed when an OSV or PyPI
  yanked-status lookup is incomplete. A transitive advisory can be accepted only
  for its exact locked version.
- The Gitleaks gate is built with Go 1.27.1 instead of end-of-life Go 1.24.11.
- Release builds install the reviewed `uv.lock` versions of `build` and `twine`.
- Dependabot waits seven days before proposing version updates, and the CI zizmor
  gate also audits `.github/dependabot.yml`.
- Added `SECURITY.md`: report vulnerabilities through GitHub private vulnerability
  reporting.

### Changed

- `mempalace_search` accepts `max_results` as an alias for `limit`. The default
  remains five results; both values must agree when supplied together.
- Search similarity is now true cosine similarity (`1 - distance / 2`; 1.0 =
  identical, about 0 = unrelated) in CLI `search`, `search_memories()`,
  `code_search()`, MCP `mempalace_search` / `mempalace_code_search`, Layer 3
  wake-up search, and `mempalace_check_duplicate`. Up to 1.14.2 these reported
  `1 - distance` (`2 × cosine - 1`, often negative). `code_search`'s
  `ranking.vector_distance` still reports the raw squared-L2 distance.
- Facts held only by the legacy global KG are copied into the configured palace's
  KG once per legacy file state, recorded by
  `~/.mempalace/knowledge_graph.sqlite3.adopted`. Facts the palace KG already
  holds stay authoritative, the legacy database is never modified, other palaces
  never receive its facts, and adoption does not block concurrent KG writers.
  Delete the marker to adopt again.
- `restore FILE` without `--palace` writes the archived KG to the configured
  palace's `<palace>/knowledge_graph.sqlite3`; `--kg-path` still overrides it.
- The package's Upstream URL now points at https://github.com/MemPalace/mempalace.

### Fixed

- Invalid metadata filters keep the backend query error with current LanceDB
  releases; they no longer report a healthy palace as damaged.
- Kubernetes Secret YAML with whitespace before a key's colon is excluded from
  mining.
- MCP mining creates or adopts the knowledge graph only after acquiring the mine
  lease and when a graph write is needed. Busy and unchanged requests preserve it.
- File context reports complete chunk totals and pagination beyond 10,000 chunks.
- MCP storage-open failures report health/repair recovery, and a cached knowledge
  graph reports a missing palace through the structured palace error.
- Installation maintenance blocks palace writes from other threads while preserving
  same-thread nesting and the supported migration fence.
- Backup publication preserves an archive created by a concurrent writer. Platforms
  without hard-link publication report a safe failure instead of replacing it.
- Updater detection preserves pipx installations through aliased custom homes.
  Installed-package checks retain the selected manager and validate recovery
  commands against the installed launcher.
- `import` no longer silently drops distinct drawers. Its dedup squared an
  already-squared distance (skipping anything above about cosine 0.78), compared
  across every wing, and let records of one file dedup each other. It now skips a
  record only when its id is already stored or repeats in the file, or when its
  target wing already held a drawer with cosine ≥ 0.9 before the import.
- `mempalace_check_duplicate` and the `mempalace_add_drawer` guard now apply the
  documented cosine ≥ 0.9 threshold; they previously matched only at about 0.95.
- The knowledge graph no longer splits between MCP and the CLI. `mine`,
  `mine-all`, `mine --watch`, `export --with-kg`, `import`, `backup create`,
  `restore`, `compress`, pre-optimize and pre-watch backups, MCP, and the watcher
  all use the selected palace's KG. Since v1.13.5, MCP could not see CLI-mined
  facts, and default backups and exports omitted MCP-written facts.
- `mine --full` (and MCP `mempalace_mine` with `full: true`) now removes drawers,
  tiny-file entries, and KG facts of deleted or newly excluded files, as a plain
  full-walk mine already did.
- The legacy Claude Code PreCompact hook no longer blocks compaction; it logs and
  exits without a decision. The Save hook counts only human prompts toward its
  interval, and both hooks mine `MEMPAL_DIR` with `--mode convos`.
- The documented rebuild validation uses `search --results 5`; `--limit` does not
  exist, so the step always failed after the palace had been quarantined.
- The legacy ChromaDB bridge command pins Python 3.12
  (`uvx --python 3.12 --from 'mempalace-code[chroma]==1.13.4' ...`), avoiding a
  chroma-hnswlib source build on Python 3.13+.
- `mempalace-code wing-migration <action> --help` names `mempalace-code
  wing-migration` in its usage line. The hash-pinned runner is unchanged, so open
  1.14.2 receipts and qualification reports stay valid.
- Bootstrap installs also link `~/.local/bin/mempalace-code-mcp`, and the
  documented MCP launcher lookup resolves symlinks.
- `update apply` keeps the `custom-models` extra, and missing-extra messages print
  one install command for the running installation.
- `fetch-model` reports the real cache size; a missing embedding cache makes
  `mine` print one error naming `mempalace-code fetch-model` instead of a
  traceback; `mempalace-code-mcp --help` shows its own name; an unreadable
  `~/.mempalace/config.json` now produces a one-time warning instead of being
  silently ignored.
- The Dependency Audit issue lists each advisory once, and a clean run on `main`
  closes it. GitHub Release notes now carry the version's changelog section, and
  recovery releases compare against the previous published release.
- The wheel and sdist include the upstream MemPalace MIT copyright and permission
  notice in `NOTICE`.

### Documentation

- Corrected install, verification, backup/restore, offline, update, hook, search,
  usage-rule, benchmark, and wing-migration documentation against the current CLI
  and code: `init` does not create a palace; uv has no `tool inject`;
  `config.json` examples are valid JSON; search is an exact flat scan with
  cosine-equivalent ranking and no ANN index; `unknown_wing_room` is the real
  filter error; README and PyPI links are absolute.
- Documented the release runbook in execution order, Dependabot and pull-request
  intake into the development trunk (never merged on public `main`), the CI gate
  set for contributors (`.[dev,spellcheck,treesitter]`), and the legacy status of
  the ChromaDB-based benchmark harnesses.
- Corrected historical changelog entries (v1.0.0, v1.1.x, v1.2.0, v1.10.1,
  v1.13.2) and upstream issue links.
- Refreshed the reviewed upstream snapshot through `8c4865f7` (2026-09-26) and
  aligned the README comparison, WHY_THIS_FORK, UPSTREAM_HARDENING, and
  COMPARISON_GRAPHIFY with it.

### Maintenance

- Pinned GitHub Actions to actions/checkout v7.0.1, actions/cache v6.1.0,
  actions/setup-python v7.0.0, and actions/setup-go v7.0.0 by full commit SHA.
- Removed the inert project `.claude/settings.json` hooks, which read an
  environment variable Claude Code never sets.
- `release_public_read.py --version-tags` lists tags in release order; the
  code-intelligence packet generator uses the canonical model cache and fails on
  an MCP exhibit error; `embed_ab_bench.py` uses the maintained query set and
  fails its LongMemEval gate loudly; `scripts/nuke_wing.py` requires `--yes` and
  uses the configured palace.

## v1.14.2 — 2026-09-21

Recovery release for the accumulated v1.14.1 changes. The immutable v1.14.1
tag stopped before artifact build when the pinned upstream head moved, so no
v1.14.1 package or GitHub Release exists.

### Changed

- Refreshed the reviewed upstream snapshot through `e038af97`; the MCP import
  fix already has an equivalent entry-point boundary in this fork, while the
  upstream sync identity and JSON audit-WAL changes belong to unsupported
  runtime owners.
- Added the failed v1.14.1 tag to the immutable orphan-tag evidence registry.
- Kept the live upstream check at the canonical pre-tag boundary so later
  upstream movement cannot strand another immutable public tag.

## v1.14.1 — 2026-09-20 (tagged, not published)

The tag remains immutable public evidence. Publication stopped before artifact
build because the reviewed upstream head changed; these changes ship in v1.14.2.

### Fixed

- Wing migration now binds live evidence to the qualified runner, updates the
  destination runtime hash after the merge, bounds retained qualification storage,
  and preserves exact recovery for the original v16 receipt.
- Wing migration receipts use the owner-controlled rule `retain until verified
  recovery or owner disposition`; the obsolete calendar deadline is rejected before
  any evidence or migration state is written.
- Installed-wheel qualification now treats the installation-wide MCP lock files as
  stable protected anchors and directly exercises the `wing-migration` CLI refusal
  without an action.
- Runtime provenance checks now accept platform-managed symlink ancestors outside
  the owned installation and source roots while still refusing symlinks inside them.

## v1.14.0 — 2026-09-18

### Added

- Added the installed wing migration operator with exact-union, snapshot, retry,
  and recovery qualification. Synthetic mining uses an independent offline copy of
  the validated canonical model cache. Exact-host live authority adds MCP maintenance
  fencing, retained recovery evidence, and an original-path zero-write runtime check.

### Changed

- Code retrieval qualification now checks current declaration owners and same-hit
  symbols across storage, default code search, and hybrid code search while exposing
  additive ranking evidence.
- Configured non-.NET wing identifiers now preserve hyphens consistently across
  standalone mining, mine-all, and fresh watcher startup. Git/folder-derived names,
  .NET solution precedence, explicit CLI overrides, historical rows, and active
  watcher snapshots retain their existing behavior.

### Fixed

- Recognized Codex rollout files that contain no complete supported conversation now fail before
  raw JSON can be filed as memory and remain eligible for retry after the transcript completes.
- Entity-registry atomic saves now bound temporary-name collision retries and surface directory
  permission failures immediately on every supported Python version.
- Existing entity registries with malformed JSON, a non-object root, or a read failure now stop
  before onboarding or programmatic setup can replace their non-regenerable contents.
- Stale-file deletion and dependent knowledge-graph and tiny-hash expiry now require
  proven regenerable sources owned by the selected project.
- Full-copy wing qualification now removes each recovered descendant trial before creating the
  next one, caps retained baseline snapshots at one, and refuses stale trial or snapshot
  generations before writing new evidence.

### Security

- Removed the unused Wikipedia lookup API from the entity registry. Legacy cached entries remain
  readable, while current packages contain no unconfigured entity-research network path.

## v1.13.8 — 2026-09-02

Recovery release for the accumulated v1.13.7 changes. The immutable v1.13.7
tag stopped before artifact build when the pinned upstream head moved, so no
v1.13.7 package or GitHub Release exists.

### Fixed

- Temporal KG queries now classify bounded, expired, and future facts against
  their full validity windows; statistics reconcile current, expired, and
  future facts. Omitted invalidation bounds retire facts at the current UTC
  instant while explicit date-only bounds remain inclusive through that day.
- Invalid KG directions return bounded argument errors, including JSON-RPC
  `-32602` through MCP.
- A decoded non-object JSON-RPC envelope returns `-32600` without terminating
  the stdio server, so the next valid request is still served.
- Concurrent first-open KG initialization now retries a short bounded
  `SQLITE_BUSY` window instead of repeating the WAL transition immediately.

### Changed

- Refreshed the reviewed upstream snapshot through `d9f05907`. Its optional
  three-tool PQL facade, temporal response buckets, and logstream coordination
  remain outside this fork because the existing typed MCP profiles already own
  the supported surface.
- Added the failed v1.13.7 tag to the immutable orphan-tag evidence registry.
- The installed-wheel release gate now exercises temporal KG classification,
  invalid direction recovery, malformed-envelope recovery, and the existing
  concurrent-watcher KG path through the built applications.

## v1.13.7 — 2026-09-02 (tagged, not published)

The tag remains immutable public evidence. Publication stopped before artifact
build because the reviewed upstream head changed; these changes ship in v1.13.8.

### Fixed

- Canonical FastEmbed mining now applies the existing 256-token contract to
  batch padding, preventing mixed-length inputs from failing with an
  `inhomogeneous shape` error.
- The pinned .NET retrieval benchmark now participates in the existing
  `release-required` aggregate, so a red or missing benchmark blocks the exact
  release candidate.
- Backup retention now treats a backup removed concurrently by another process
  as an idempotent success while still reporting other filesystem failures.
- Watcher startup now reports whether post-mine optimization was refused by a
  safety check or failed with an error, with a direct health-check recovery step.
- Concurrent watchers can initialize one fresh palace safely: Lance table
  creation is idempotent, and SQLite knowledge-graph WAL setup retries one
  initial busy collision without hiding unrelated failures.

## v1.13.6 — 2026-09-01

### Fixed

- Concurrent MemPalace processes can safely initialize the same canonical FastEmbed
  cache without colliding on a shared provenance temporary file.
- Manual `mempalace-code update apply --yes` works again on macOS for supported `uv tool`, `pipx`, and bootstrap-venv installs, using safe launchd coordination of all attributable loaded `com.mempalace.watch*` agents. Scheduled package updates remain Linux systemd-user only. macOS users on v1.13.5 need one upgrade through their owning installer before future self-updates work; see `docs/UPDATES.md`.
- Exact-SHA release workflow lookup now uses the bounded 100-run GitHub window and stays fail-closed beyond it.

## v1.13.5 — 2026-09-01

Patch release for ingest source safety, ChromaDB runtime retirement, explicit
update and install opt-ins, alias target containment, and stricter MCP argument
validation.

### Added

- Non-regular/FIFO ingest source guard (`INGEST-NONREGULAR-SOURCE-GUARD`): sources that are not regular files are rejected before any miner state is mutated.

### Changed

- Installed CLI paths now provide consistent project detection, confirmation output, and machine-reconcilable recovery commands.
- ChromaDB runtime and migration bridge retired: current packages contain no Chroma extras. Retired backend or `migrate-storage` invocations stop before mutation and print the isolated 1.13.4 recovery command. Back up the Chroma source before upgrading; default LanceDB users require no action (`CHROMA-MIGRATION-ADVISORY-SUNSET`).
- `mine-all`, `watch <dir>`, and `watch <dir> schedule` now ignore symlinked project and initialization markers, including `.git`. Replace the symlink with a supported in-project marker — a real `.git` directory or a regular marker file — then rerun the original command (`WATCH-ROOT-PROJECT-MARKER-CLASSIFICATION-REUSE`).
- Update and install flows surface safe opt-in choices explicitly to agents and users (`AGENT-INSTALL-UPDATE-OPT-IN-FLOW`).
- Alias target directory is now contained to the explicitly configured path (`INSTALL-ALIAS-TARGET-CONTAINMENT`).
- Agent instruction rules are installed as a delimited managed block, so reinstalls update the block in place instead of appending a second copy.
- Removed the redundant daily/manual GitHub `Upstream drift` workflow that produced recurring notifications; fail-closed live drift checks remain in the pre-tag and tag-publish release paths (`REL-REMOVE-SCHEDULED-UPSTREAM-DRIFT`).
- Synchronized package, lockfile, README badge, Agent Plugin manifest, and generated quality scorecards on version 1.13.5.

### Fixed

- Public version-tag admission now aggregates active rulesets and stops reporting omitted private bypass data as zero actors. Credential-free checks continue to require restricted creation, update, and deletion while bypass identity remains an owner-verified repository setting.
- Explicit `version-check --check-now` now honors the process-level `MEMPALACE_VERSION_CHECK` kill switch: `0` and invalid values fail closed before PyPI access with a concrete recovery command; persisted opt-out remains overridable when the environment override is absent.
- `mempalace-code init` now rejects symlink, FIFO, socket, and directory destinations for `mempalace.yaml` and enabled `entities.json` output before scanning, then writes regular outputs atomically without changing existing file modes or following a destination swapped after validation (`INIT-CONFIG-IRREGULAR-DESTINATION-GUARD`).
- Split outputs now refuse FIFOs, symlinks, hardlinks, and other unsafe synthesized targets without hanging or following them; partial failure retains the source, reports created outputs, and exits nonzero (`UPSTREAM-POST-3-7-1-DRIFT-REVIEW`).
- Forced restore now stages LanceDB replacement and restores the previous palace when later publication fails. If rollback ownership is lost, the prior Lance tree remains in a reported recovery directory instead of being deleted.
- JSONL export/import now preserves `line_start` and `line_end`, so imported mined drawers remain readable through `mempalace-code read` instead of degrading to stale pointers.
- `install-alias` now binds the legacy `mempalace` command to the actually invoked `mempalace-code` launcher, including pipx/uv symlink launchers and the dedicated `mempalace-code-alias` entry point, even when ambient `PATH` contains another same-named executable.
- MCP tool calls reject non-object and undeclared arguments with JSON-RPC `-32602`, and a malformed request no longer ends the session — the next valid request is still served.
- Degraded CLI and onboarding paths handle malformed or absent input safely.
- The upgrade notice now prints a usable command for ordinary pip installs: a version-pinned `-m pip install --upgrade` bound to the interpreter that is running the check, shown only when the install is classified as plain pip. Managed `uv tool`, `pipx`, and bootstrap-venv installs keep their `mempalace-code update` commands and are never told to pip-upgrade behind their manager's back.

## v1.13.4 — 2026-08-12

Hotfix for the final public release-status verification path.

### Fixed

- The six-surface release status gate now preserves the complete shared
  install-smoke subprocess contract, including JSON-RPC stdin for the installed
  Agent Plugin MCP probe and the configured timeout. A CLI-boundary regression
  prevents future adapter drift.

### Changed

- Synchronized package, lockfile, README badge, and Agent Plugin manifest on
  version 1.13.4 after the immutable v1.13.3 publication.

## v1.13.3 — 2026-08-12

Recovery release for the upstream-drift failure that stopped v1.13.2 before
build and publication.

### Fixed

- The canonical pre-tag release preflight now has an explicit live-upstream
  mode. It fails closed before an immutable tag is created when upstream
  `develop` moved or its read-only head lookup cannot be trusted; the default
  preflight remains deterministic and network-free.
- Documentation drift checks now keep the exact live pre-tag command aligned
  across the release guide, release and release-prep skills, and the upstream
  comparison.

### Changed

- Refreshed the evidence-bounded upstream comparison against upstream 3.7.0 at
  commit `b2104238d4491654f17118d12cf876ac5e41a0cf`, including current embedding,
  date-search, provider, source-adapter, logstream, and Codex-plugin claims.
- Synchronized package, lockfile, README badge, Agent Plugins manifest, and
  generated quality scorecards on version 1.13.3.

## v1.13.2 — 2026-08-11 (tagged, not published)

The tag remains immutable public evidence. The live upstream-drift check stopped
publication before build, so no v1.13.2 package or GitHub Release exists. These
changes (portable Agent Plugins packaging and collision-safe release identity
checks) first shipped in v1.13.3.

### Added

- The installed distribution now includes a portable Agent Plugins 1.0 package,
  an agent-oriented skill, vendored offline schemas, and the stable
  `mempalace-code-mcp` launcher. Its portable `mcp.json` defaults to the four-tool
  `minimal` profile; direct MCP registration supports the `kg`, `code`, `notes`,
  and `full` profiles when a workflow needs a broader surface. Locate the installed
  package with `mempalace-code agent-plugin path`.

### Fixed

- Release preflight now rejects reuse of a version whose existing `v{version}`
  tag resolves to another commit. Missing tags and matching tagged builds remain
  valid, while unexpected Git lookup failures and empty identities fail closed.

## v1.13.1 — 2026-08-10

Patch release for systemd-user scheduled auto-updates.

### Fixed

- Generated systemd-user units now use the admitted absolute `uv` or `pipx`
  manager path under minimal systemd environments. A scheduled run whose exact
  current stable wheel is already installed exits 0 as a no-effect `up-to-date`
  no-op; verified bounds cover its lack of update-log, state-write, palace-file,
  and disk effects. Malformed provenance and unsafe `PATH` characters fail
  closed. Manual apply and actionable scheduled failures remain nonzero.

## v1.13.0 — 2026-08-10

Minor release for MCP protocol compatibility, bounded agent discovery, safer
scoped palace operations, watcher lifecycle stability, and executable release
quality gates.

### Added

- Stable MCP **2026-07-28** negotiation through the official Python MCP SDK 2.x,
  while preserving legacy `initialize` clients and the existing stdio entrypoints.
- Bounded `mempalace-code status --summary` output for agent-safe drawer, taxonomy,
  and storage discovery.
- Subprocess-level golden CLI scenarios covering init, mine, no-op mine, status,
  search, read, export, import, backup, restore, and watch from installed artifacts.
- Canonical architecture, documentation-drift, performance-budget, public-safety,
  package-content, installed-metadata, and workflow-summary gates shared by local
  verification and CI.
- Public-safe quality evidence for every `AUTOPILOT-DEMO-*` item, including the
  enforcing command and real CLI, MCP, package, or API boundary where applicable.
- Compact benchmark fixture facts that keep published token-savings claims tied to
  a reproducible corpus and query set.
- Machine-readable retrieval-quality facts, complete README coverage for all 29 MCP
  tools, and CI compatibility coverage for every supported Python 3.11–3.14 runtime.

### Changed

- Explicit wing and room filters are validated against the palace taxonomy before
  retrieval across CLI, Python, and MCP surfaces. Unknown identifiers return bounded,
  advisory suggestions; valid scopes with no matches remain successful empty results.
- Token-savings documentation now reports the refreshed canonical fixture: 14.5x
  median and 33.8x peak fewer tokens for its 20-query workload.
- PyPI publishing is tag-only, validates tag-to-version and tag-to-main
  provenance, checks wheel/sdist metadata, serializes concurrent release work,
  and creates the GitHub Release only after trusted publishing succeeds.
- Offline guidance now distinguishes standard CLI/MCP operation from the explicit
  low-level `EntityRegistry.research()` Wikipedia lookup.

### Fixed

- Explicit `--palace` backup, restore, mining, and pre-optimize paths now form a
  complete data boundary: absent palace-local KG state is omitted and default-global
  graph data is never imported into a scoped archive.
- True no-op incremental mining proves the no-op before loading the embedder,
  creating an archive, optimizing storage, or growing palace disk usage.
- Watcher runs reuse one warmed store/model lifecycle across remine cycles, keep
  post-warm-up RSS, file descriptors, archives, and disk growth bounded, and shut
  down cleanly on SIGINT.
- Watcher startup rejects dangling or unreadable source symlinks before creating a
  backup or entering a restart loop.
- Search-to-read accepts filesystem-equivalent macOS `/tmp` and `/private/tmp`
  spellings while retaining traversal, ambiguity, and external-path guards.
- Backup archives, JSONL imports, and project configuration failures reject unsafe
  or malformed inputs before mutating palace state.

## v1.12.1 — 2026-07-12

Patch release for named systemd-user watcher coordination in the opt-in updater.

### Fixed

- `mempalace-code update status` and `apply` discover an attributable active named watcher unit, including root-specific units such as `mempalace-watch-srv-dev.service`.
- Discovery refuses before package or service mutation when the watcher is ambiguous, malformed, unrelated, or unavailable.
- Apply and rollback coordinate the exact selected watcher unit.

## v1.12.0 — 2026-07-12

Minor release for the opt-in `mempalace-code update` workflow.

### Added

- Explicit status, check, apply, and disabled-by-default systemd-user scheduler commands for package updates.
- Canonical PyPI provenance checks, extras preservation, exclusive operation leasing, watcher coordination, staged validation, and rollback.

### Changed

- Package metadata, lockfile, README version shield, and updater fixtures now use the v1.12.0 release baseline.

## 2026-06-19 · AUTOPILOT-DEMO-PUBLIC-SAFETY-COMMITTED-MODE

Add committed-tree public-safety scan mode to `scripts/public_safety_scan.py` for release verification that inspects HEAD independently of worktree state.

## v1.11.0 — 2026-06-18

Minor release for release-readiness gates, dependency audit automation, offline
search guards, watcher reliability, and clearer CLI recovery guidance.

### Added

- Code-intelligence demo packet with deterministic public exhibits: generated fixture
  project mined, searched, and read via real CLI with exact commands and normalized
  output captured in `docs/demo/code-intelligence-packet.{md,json}`.
- Generation script `scripts/gen_code_intelligence_packet.py` with `--check` mode
  for drift detection and public-safety validation; wired into `/verify` and CI.
- Comprehensive test suite for packet generation with coverage for output
  normalization, known-answer retrieval assertions, and artifact cleanup.
- Dependency upgrade/audit gate covering proposed dependency changes, current
  resolver audit checks, CI integration, allowlist handling, and documentation.
- Weekly scheduled dependency audit workflow for the current dependency graph.
- Six-surface release publication status gate covering publish remote tags,
  branch tests, PyPI publish workflow status, GitHub Release metadata, PyPI JSON,
  and fresh install smoke.
- Watcher startup readiness markers for `watch_and_mine` and `watch_all`, making
  daemon initialization distinguishable from stale post-recovery log entries.

### Changed

- Human-facing CLI failures now prefer explicit `Next:` recovery guidance across
  search, read, export, backup/restore, watch status, mine-all, compress, health,
  cleanup, and model-fetch flows.
- Pipe-sensitive commands keep machine-readable output clean: `read` failures and
  `export --out -` diagnostics go to stderr, and generated backup/watch schedule
  snippets remain on stdout while install hints go to stderr.
- Legacy Claude Code hook prompts now give concise MCP save contracts instead of
  broad "save everything" instructions, while Codex/Gemini docs point to MCP +
  canonical usage rules.

### Fixed

- `watch_and_mine` and `watch_all` now refuse uninitialized roots before starting
  macOS FSEvents observers, preventing runaway watcher churn on broad local roots.
- Cached Hugging Face model fetch and search paths are guarded by subprocess-level
  offline regressions that catch token warnings or metadata network calls.
- `watch status` now reports the top-level launchd service state instead of
  nested coalition state from `launchctl print`.
- Release status gate no longer requests unsupported `gh release view --json
  isLatest`; latest release is checked through `gh release list`.
- Release install smoke subprocesses are bounded by a timeout so public-surface
  diagnostics cannot hang indefinitely on resolver/network stalls.
- Release gate token sanitization avoids self-matching scanner literals while
  still redacting GitHub and PyPI token-shaped values from diagnostics.
- `search --palace <missing>` now fails with a clear stderr diagnostic instead
  of reporting an empty result set.

### Removed

- Ignored `.tasks/` and `docs/audits/` Autopilot artifacts are no longer tracked
  in the public tree.

## v1.10.4 — 2026-06-06

Patch release for public quality/demo gates after v1.10.3.

### Added

- Deterministic public quality scorecard artifacts under `docs/quality/`, with
  Markdown and JSON output generated by `scripts/quality_scorecard.py`.
- Repo-wide public-safety scanner for tracked and staged files:
  `python scripts/public_safety_scan.py --tracked --staged`.
- Public-safe multi-agent workflow review protocol for future quality work.
- Strict Pyright slice config for stable low-level modules, gated in CI and
  `/verify`.
- Detailed Autopilot demo backlog items for dependency audit CI, release status
  checks, committed-tree public-safety scanning, scorecard metric expansion,
  architecture guards, CLI/MCP contracts, docs drift guards, and workflow
  effectiveness checks.

### Changed

- `/verify` and CI now run public-safety, scorecard freshness, and strict-slice
  typecheck gates in addition to lint, format, tests, and basic Pyright.
- Ruff global ignores were reduced from 33 to 3; older package/test debt remains
  scoped to per-file ignores so new scripts inherit stricter rules.
- Suppression scanning now uses Python tokenization so strings/docstrings that
  mention `# type: ignore` do not count as live suppressions.
- `scripts/quality_scorecard.py --check` now fails when committed scorecard
  artifacts are stale.

### Removed

- `.verify-state` is no longer tracked and is ignored as a local-only verification
  baseline.

## v1.10.3 — 2026-06-05

Follow-up patch for the v1.10.2 release: fixes the hosted test failure, refreshes
audited dependency locks, and removes ignored local task/audit artifacts from
the tracked public repository.

### Fixed

- Project mining now hard-excludes the active palace storage directory from
  scan inputs, preventing LanceDB storage files from being indexed or counted as
  tiny source files when the palace lives inside the project root.

### Changed

- The deprecated `.[chroma]` optional extra is capped below ChromaDB 1.x while
  GHSA-f4j7-r4q5-qw2c affects the available 1.x line.
- `uv.lock` now resolves the default and optional test stacks to audited current
  package versions, including LanceDB 0.33.0 and fixed transitive web stack
  dependencies.

### Removed

- Ignored Autopilot task/audit artifacts and a private local benchmark result
  file are no longer tracked in the public repository.

### Added

- Backlog and release/verification rules for audited dependency upgrades: check
  current and target versions against advisory data, audit a fresh resolver
  environment, and test clean CI-like installs before changing dependency
  ceilings or publishing a release.
- Autopilot demo quality backlog and roadmap covering public scorecards,
  static-analysis ratchets, real CLI/MCP contracts, architecture guards,
  security boundary tests, performance budgets, and docs drift guards.

## v1.10.2 — 2026-06-04

Patch release for the local-first embedding path.

### Fixed

- `restore` now scopes KG writes to the `--palace` path instead of the global
  default.
- `watch` now mines and watches an initialized root directory directly, and
  emits a clear diagnostic when no projects are found.
- Cached `search`, `mine`, and MCP search paths now load the sentence-transformers
  model with local-only resolution first, avoiding Hugging Face metadata requests
  after the setup download has already populated the cache.
- Re-running `mempalace-code fetch-model` on an already cached model now verifies
  the local cache instead of performing an online-capable Hub lookup.
- Suppressed third-party Hugging Face token warnings and weight-loading progress
  during cached model resolution; MemPalace keeps only its own concise status
  output.
- LanceDB optimize and cleanup now re-open the table and verify a fresh handle
  after maintenance. This catches missing-fragment failures that only appear for
  the next process instead of trusting a stale in-memory table handle.
- LanceDB upserts now retry once with a freshly opened table when Lance reports
  a missing fragment from a stale handle during merge-insert.

### Added

- `preflight mirror` CLI command and docs warning that delete-mode rsync against
  palace state can silently remove remote-owned data.
- Regression tests for cached local model resolution, explicit offline mode,
  local filesystem model paths, idempotent `fetch-model`, and forced re-download.
- Backlog item `STORE-HF-CACHED-SEARCH-SUBPROCESS-GUARD` for a future
  socket-blocked subprocess guard covering CLI stdout/stderr and network calls.

### Verified

- Real CLI smokes for cached `fetch-model`, normal search, explicit-offline
  search, and palace health.
- Focused storage and CLI command suites plus the network-marked offline gate.

## v1.10.1 — 2026-05-26

Patch release after the v1.10.0 publish. Focus: real CLI/MCP smoke fixes,
read-only no-embedder paths, and release-check tooling.

### Added

- Disposable `scripts/migrate_storage_smoke.py` release smoke for Chroma -> Lance
  migration. It generates a tiny legacy Chroma source, runs the real
  `migrate-storage` CLI, verifies source/destination counts, checks searchable
  migrated content, and exercises the non-empty destination guard.
- `mempalace_kg_query`, `mempalace_kg_timeline`, and architecture/KG relationship
  outputs now expose `source_file` provenance when it is present.

### Fixed

- MCP `delete_drawer` and `delete_wing` now work after read-only MCP calls in a
  fresh offline home without starting the embedding model or returning a false
  "No palace found".
- Read-only CLI/MCP paths (`status`, `health`, `read`, `export`, backup metadata,
  graph/layer traversal, dry-run maintenance) avoid unnecessary embedder startup.
- `python -m mempalace_code.cli ...` no longer emits the `runpy` warning caused by
  eager package-level CLI imports; the `mempalace-code` console entrypoint remains
  compatible.
- `export --out -` now routes progress and summary text to stderr, keeping stdout
  as pure JSONL so it can be piped directly into `import -`.
- `backup --out FILE create` now writes to the requested archive path instead of
  falling back to the default backups directory.
- `search` now prints the full stored source path so it can be copied into `read`.
  `read` also resolves unique basename and path-suffix matches within a wing.
- Tiny non-empty source files that produce no chunks are reported separately from
  already-filed skips, and unchanged tiny files are skipped on later incremental
  mines via a small per-wing hash sidecar.

### Verified

- Real MCP stdio smoke for delete-after-read and KG provenance.
- Real CLI smoke for export-to-import piping, backup `--out`, source-path read
  discovery, tiny-file mining, migrate-storage happy path/boundary/guard, and
  `python -m mempalace_code.cli` warning removal.
- Full release gate: 2229 tests passed, 4 deselected.

## 2026-05-23 · UPSTREAM-KG-TEMPORAL-VALIDATION

Validate KG temporal inputs (reject inverted validity windows, enforce ISO-8601 dates) and expose `valid_to` and `source_file` on `mempalace_kg_add`.

Current command/package names: the CLI is `mempalace-code`, the import package is
`mempalace_code`, and the MCP module is `python -m mempalace_code.mcp_server`.
Older historical entries may mention legacy `mempalace` names that were valid
when those changes landed.

## v1.10.0 — 2026-05-23

### Changed

- Managed scheduled backups now default to keeping the newest 14 archives.
  `pre_optimize` backups keep their newest-5 default, `manual` backups remain
  unbounded, and explicit `backup_retain_count=0` preserves keep-all semantics
  for every kind.
- Generated scheduled-backup snippets use managed `backup create --kind scheduled`
  archives so scheduled backups participate in kind-aware retention by default.

### Fixed

- Successful `safe_optimize()` runs now perform best-effort verified Lance
  stale-version cleanup after compaction/readability checks, reducing repeat
  backup bloat from old table versions.
- Backup, restore, install, and historical plan docs now consistently describe
  scheduled retention, explicit keep-all behavior, and post-optimize stale-version
  cleanup.

## v1.9.0 — 2026-05-12

### Added

- First-class Lua support in the code miner: `.lua` extension detection, structural
  chunking for `function`, `local function`, `M.method`, and `Class:method`
  declarations, module-table detection, Lua symbol metadata, and
  `code_search(language="lua")` filtering.
- First-pass static Ruby symbol extraction for classes, modules, methods,
  singleton methods, `attr*` declarations, and constants. Rails DSL and
  metaprogramming are intentionally not interpreted.
- First-class Helm indexing for raw charts: `Chart.yaml`, `values*.yaml`, and
  `templates/` YAML/Go-template files are mined as `language="helm"` with chart,
  values, and rendered-object-kind metadata where statically visible. Templates
  are not rendered.
- First-class Ansible indexing for playbooks, role tasks/handlers/defaults/vars,
  and static inventory files as `language="ansible"` with play, task, handler,
  vars, role, and inventory symbol metadata. Jinja expressions and inventory
  semantics are not evaluated.
- Strictly opt-in PyPI new-version checks:
  `mempalace-code version-check --enable/--disable/--status/--check-now`, with
  TTY prompt on first interactive run, interval throttling, stderr-only automatic
  hints, and zero network calls by default.
- Static MCP tool profiles (`full`, `minimal`, `kg`, `code`, `notes`) plus
  `--tools`, `--include`, and `--exclude` startup flags for per-client tool
  subsetting.
- Pyright is now part of the dev dependency set and has a non-gating CI baseline
  job while the existing diagnostics are worked down.

### Changed

- `mempalace_code_search` language and symbol-type hints now include `lua` and
  `local_function`, plus the Ruby, Helm, and Ansible labels/symbol types.
- `mempalace_code_search` now accepts 45 searchable language labels generated
  from the shared miner catalog.
- `cli.py` and `miner.py` were split into focused command/mining modules while
  preserving their public compatibility facades.
- `palace_graph` now uses typed graph payload sets internally.
- Pre-optimize backups are bounded by default to the newest 5 managed archives
  unless `backup_retain_count` is explicitly set; manual and scheduled backups
  remain keep-all by default.
- The release gate collected 2025 tests.

### Fixed

- Added Go and Rust tree-sitter regression tests proving blank-line-detached
  comments/attributes are not absorbed into the following declaration chunk.

## v1.8.1 — 2026-05-03

### Fixed

- Watcher disk-budget skip warnings now print on the first skipped cycle even
  on fresh systems where the monotonic process clock is still below the
  throttle interval.

## v1.8.0 — 2026-05-03

### Added

- LanceDB storage cleanup: `mempalace-code cleanup` reclaims stale Lance
  versions/fragments after optimization, with dry default retention and an
  explicit `--unsafe-now` emergency mode.
- Disk-budget guards for backup and watcher loops. Backups now fail before
  opening archive files when projected post-backup free space would fall below
  the configured floor; watchers skip write cycles while the palace is under
  budget.
- `mempalace-code watch <dir> status` reports free space, palace/backups size,
  configured threshold, and macOS launchd state.
- `code_search(..., rerank="hybrid")` and the MCP `mempalace_code_search`
  `rerank` argument expose BM25-style token-overlap reranking for code search.
- Conversation normalization now covers Gemini CLI JSONL and compacts Claude
  Code tool-use/tool-result blocks.

### Changed

- .NET retrieval benchmark baseline on the pinned CleanArchitecture corpus is
  now R@5 0.900 / R@10 1.000 in vector mode; local hybrid rerank comparison
  measured R@5 1.000 / R@10 1.000 on 2026-05-03.
- Generated `entities.json` files from init/entity detection are skipped during
  project mining by default, unless explicitly force-included.
- `MEMPALACE_BACKUP_MIN_FREE_BYTES` and `backup_min_free_bytes` remain supported
  as compatibility aliases for the newer `backup_disk_min_free_bytes` floor.
- The release gate collected 1769 tests.

### Fixed

- MCP request handling tolerates `params: null`, `arguments: null`,
  notification messages, and client noise keys such as `wait_for_previous`.
- Search/read paths tolerate rows with missing or `None` metadata without
  crashing.

## v1.7.0 — 2026-05-02

### Added

- Architecture extraction mode: `mempalace-code mine` now emits higher-level KG
  facts for .NET (C#, F#, VB.NET) and Python projects, including pattern, layer,
  namespace, and project membership facts.
- Architecture fact refresh is now wing-scoped, so re-mining one project no
  longer invalidates architecture KG facts from other projects in the same
  palace.
- Multi-repo palace sync: `mempalace-code mine-all` now mines multiple initialized
  projects into one palace with one wing per project, explicit `wing:` overrides,
  git-remote/folder wing auto-naming, duplicate-wing rejection before mining, and
  incremental per-repo re-mining by default.
- Release-grade coverage for backup/restore CLI dispatch, storage migration CLI
  passthrough/error handling, Python multi-import dependency extraction,
  devops/config file scanning, benchmark CI gates, watcher rule reloads, and
  tree-sitter detached-comment behavior.

### Changed

- The shipped Python import namespace is `mempalace_code`; docs and generated
  scheduler snippets prefer `mempalace-code` / `python -m mempalace_code` while
  preserving the source-checkout `mempalace.mcp_server` compatibility shim.
- Package metadata now matches the Python 3.11+ support floor.

### Fixed

- Watchers reload `scan_skip_dirs`, `scan_skip_files`, and `scan_skip_globs`
  without restarting `mempalace-code watch`.
- Generated backup/watch scheduler fallbacks no longer reference the legacy
  `python -m mempalace` module path.

## 2026-05-02 · ARCH-EXTRACTION-MODE

Architecture extraction mode: `mempalace-code mine` now runs a post-mining pass
that emits higher-level KG facts for .NET (C#, F#, VB.NET) and Python projects.

### Added

- `mempalace_code/architecture.py` — new module with pattern detection
  (`is_pattern`: Service, Repository, Controller, ViewModel, Factory), layer
  classification (`is_layer`: UI, Business, Data, Infrastructure), namespace
  tagging (`in_namespace`), and project membership (`in_project`).
- `KnowledgeGraph.invalidate_by_source_file` gains an optional `predicates`
  parameter so architecture facts can be refreshed without expiring type
  dependency facts (implements, inherits, depends_on, etc.).
- Architecture config block in `mempalace.yaml` under `architecture:` — supports
  custom `patterns` (name, suffixes, explicit `type_names`) and `layers`
  (name, namespace_globs, type_suffixes, priority). Invalid rule entries are
  silently ignored; the pass continues with built-in defaults.
- KG queries: `entity="Service", direction="incoming"` shows all services;
  `entity="Data", direction="incoming"` shows all data-layer types.

## 2026-05-02 · FUT-MULTI-REPO

Multi-repo palace sync: `mine-all` command mines multiple project directories into one palace with per-repo wing isolation, wing auto-naming from git remote/folder, and incremental per-repo re-mining.

## 2026-05-01 · Recent completed task review

### Added

- `MINE-SCAN-RULES-LIVE-RELOAD`: watcher loops now reload `scan_skip_dirs`,
  `scan_skip_files`, and `scan_skip_globs` between scan cycles, so app-level
  exclude changes take effect without restarting `mempalace-code watch`.
- `QUAL-E2E-REMAINING-MODULES`: end-to-end coverage now includes `convo_miner`,
  `layers`, and `palace_graph` scenarios, including idempotent conversation
  re-mining, tiered context loading, tunnel detection, traversal, and missing-room
  boundary behavior.

### Changed

- `CLEAN-ONBOARDING`: `mempalace-code init` is config-file-first by default;
  interactive guided setup is routed through explicit onboarding paths instead
  of blocking the normal init flow.
- The shipped Python import namespace is now `mempalace_code`. Packaged
  `mempalace-code` installs no longer claim the top-level `mempalace` module,
  allowing same-environment coexistence with upstream/vanilla MemPalace.
- New MCP setup examples use `python -m mempalace_code.mcp_server`. Source
  checkouts keep a minimal `mempalace.mcp_server` shim so older repo-local
  Codex/Autopilot configs with checkout `PYTHONPATH` continue to start.

### Fixed

- `MINE-SCAN-GLOB-DIR-PRUNE`: glob rules that cover an entire generated
  directory now prune that subtree during the walk instead of filtering only
  after file discovery.
- Legacy hook fallbacks and active docs now call `mempalace-code` or
  `python -m mempalace_code`, matching the renamed package.

## 2026-05-01 · MINE-APP-SCAN-EXCLUDES-PR4

App-level scan excludes (`scan_skip_dirs`, `scan_skip_files`, `scan_skip_globs`) implemented in miner and watcher with hardened, tested outputs.

## v1.6.2 — 2026-05-01

### Added

- Shared language catalog for miner detection, `code_search` validation, and MCP language hints.
- `code_search(language=...)` now accepts Kotlin, XML project files, and Perl shebang-detected files, matching mined language labels from the catalog.

### Changed

- The `mempalace_code_search` MCP language description is generated from the same catalog used by search validation, reducing future drift when language support changes.
- PR #4's scan-exclude proposal is split into backlog item `MINE-APP-SCAN-EXCLUDES-PR4` instead of being merged with the catalog refactor.

## v1.6.1 — 2026-04-30

### Added

- Markdown section metadata in mined drawers: heading, heading level, heading path, document section type, and flags for Mermaid diagrams, fenced code blocks, and Markdown tables.
- `search_memories` now returns Markdown section context with each result when available.

### Changed

- Markdown prose chunking treats `#` through `######` headings as section boundaries and preserves section metadata through small-section merges and oversized-section splits.

## v1.6.0 — 2026-04-27

### Added

- Code retrieval benchmark for mempalace itself, with dataset validation and malformed-dataset hardening.
- .NET benchmark release pin: `jasontaylordev/CleanArchitecture` `v7.0.0` at `5a600ab8749c110384bc3bd436b9c67f3067b489`; current baseline is R@5 0.600 / R@10 0.850.

### Changed

- Code mining cleanup defaults: entity detection is opt-in during init, spellcheck is disabled by default for code mining, and emotional extraction is opt-in for conversation mining.
- Search and health paths avoid unnecessary LanceDB vector-column materialization and return full `source_file` paths consistently.
- README and install docs now document `--detect-entities`, its sampling limits, output file, and code-repo caveats.

### Fixed

- ChromaDB count fallbacks for status/taxonomy views.
- Kubernetes YAML separator handling inside block scalars.
- C# expression-bodied property extraction, Java package-private method extraction, Swift distributed actor detection, HCL block boundaries, and JSX/TSX language filters.
- Architecture MCP reference coverage and `extract_reusable` glue classification.

## 2026-04-26 · EXTRACT-REUSABLE-REFERENCES-PROJECT-GLUE

Promote extract_reusable entities to glue when they reference platform projects.

## 2026-04-26 · ARCH-REF-COVERAGE

Add find_references coverage for depended_by and referenced_by relationship categories.

## 2026-04-26 · HEALTH-SCAN-PROJECTION

Use projected metadata scans for health check and recovery probes to avoid vector-column materialization.

## 2026-04-26 · STORE-SEARCH-SOURCE-FILE-FULL-PATH

Return full source_file paths from search_memories to match code_search.

## 2026-04-26 · MINE-LANCE-VECTOR-SCAN

Harden LanceStore metadata scans to avoid vector-column materialization.

## 2026-04-25 · STORE-CHROMA-COUNTBY-FALLBACK

Add ChromaDB count fallbacks so wings, rooms, taxonomy, and status reflect existing drawers.

## 2026-04-25 · TEST-STORAGE-EDGE

Add LanceStore edge-case tests for empty ID lookups and SQL filter operators.

## 2026-04-25 · MINE-K8S-YAML-SEPARATOR

Keep Kubernetes YAML document separators inside block scalar values from splitting manifest chunks.

## 2026-04-25 · CLEAN-EMOTION-EXTRACT

Remove emotional memories from default general extraction while keeping them opt-in for conversation mining.

## 2026-04-25 · CLEAN-SPELLCHECK

Disable spellcheck by default for code mining while keeping conversation mining spellcheck enabled.

## 2026-04-25 · CLEAN-ENTITY-DETECT

Make heuristic people/project detection opt-in during init.

## 2026-04-25 · STORAGE-BACKUP-RETENTION

Prune pre-optimize backup archives according to configurable retention settings.

## 2026-04-25 · MINE-K8S-LARGE-DOC

Propagate Kubernetes manifest symbol metadata across large-document sub-chunks.

## 2026-04-24 · MINE-SWIFT-DISTRIBUTED

Detect Swift distributed actors as mining boundaries and symbols.

## 2026-04-24 · MINE-CSHARP-EXPR-BODY

Detect C# expression-bodied properties as mining boundaries and symbols.

## 2026-04-24 · MINE-JAVA-PKG-PRIVATE-METHODS

Extract package-private Java methods during symbol extraction.

## 2026-04-24 · CODE-SEARCH-LANG-JSX-TSX

Add jsx and tsx code_search language filters for React and TypeScript projects.

## 2026-04-24 · MINE-HCL-BOUNDARY-MODERN

Add Terraform 1.1+ HCL block boundaries for moved, import, check, and removed.

## v1.5.0 — 2026-04-21

### Added

- **5 new languages in the code miner:**
  - **Dart** — classes, mixins, extensions, enums, functions; named/factory constructors, async/await (MINE-DART)
  - **Scala** — classes, case classes, objects, traits, enums, functions; implicits, type aliases, generics, access modifiers (MINE-SCALA)
  - **Kubernetes manifests** — Deployments, Services, ConfigMaps, Secrets, Ingresses, CRDs from `.yaml`/`.yml`, indexed by kind, namespace, name, labels (MINE-K8S)
  - **PHP** — classes, interfaces, traits, enums (PHP 8.1+), functions, methods, namespaces; Laravel / WordPress / Symfony project recognition (MINE-PHP)
  - **Swift** — classes, structs, enums, protocols, functions, properties, extensions, actors, async/await (MINE-SWIFT)
- **2 new MCP tools:**
  - `mempalace_mine` — agents can trigger incremental or full project re-mining without CLI access; returns structured counts of files processed and drawers filed (MCP-MINE-TRIGGER)
  - `mempalace_file_context` — returns all indexed chunks for a specific source file, ordered by `chunk_index`; useful for reviewing what was mined, handling deleted/renamed files, or getting ordered file context without reading from disk (MCP-FILE-CONTEXT)

### Changed

- **LLM usage rules rewritten as LLM-agnostic** — `docs/LLM_USAGE_RULES.md` now targets any MCP-capable agent (Claude Code, Codex, Cursor, Windsurf, Continue, Zed, Aider, …); routing table maps 16 common tasks to the right specialist tool; `MEMPALACE_AGENT_NAME` env var for diary attribution; extended Never list covering destructive-delete guards, diary non-authoritativeness, and absence-from-search-miss; correction recipe added. `docs/AGENT_INSTALL.md` §7.3 synced. README's misleading "AI learns the protocol automatically" claim replaced with a concrete pointer to the usage rules. (LLM-USAGE-RULES)

## v1.4.1 — 2026-04-20

### Changed
- **Docs: hooks are legacy** — MCP tools + usage rules are now the recommended approach for all agents (Claude Code, Codex, Cursor); hooks demoted to optional Claude Code-only extra
- **Docs: unified saving story** — README, AGENT_INSTALL, and hooks README all consistently describe watcher for code mining + MCP for conversation context

## v1.4.0 — 2026-04-19

### Added
- **Watcher quiet mode** — re-mines suppress verbose output; only logs a one-line summary when drawers are actually filed; no-op commits produce zero log noise; optimize skipped on empty batches
- **Per-project `bin/` skip** — `bin/` no longer globally skipped; only excluded when .NET project markers (`.csproj`, `.sln`, `.fsproj`, `.vbproj`) are present (MINE-BIN-SKIP-DIRS)
- **Kotlin nested generic receiver** — `fun <T> List<Pair<K,V>>.ext()` now parsed correctly (MINE-KOTLIN-GENERIC-RECEIVER-NESTED)
- `mine()` now returns stats dict (`files_processed`, `drawers_filed`, `elapsed_secs`)

### Fixed
- **Watcher on-commit detection** — `watchfiles.DefaultFilter` ignores `.git/` by default; on-commit mode now passes `watch_filter=None` so `.git/refs/heads/` changes are detected
- **Watcher log buffering** — flush Python stdout/stderr before restoring file descriptors to prevent mine() output leaking to real stdout
- **HuggingFace/safetensors noise** — suppress BertModel LOAD REPORT and progress bars via OS fd-level redirect during model init

## v1.3.0 — 2026-04-19

First-class C#/.NET support — delivers [rergards/mempalace-code#1](https://github.com/rergards/mempalace-code/issues/1) in full.

### Added
- **C# structural mining** — parse `.cs` files by namespace, class, interface, enum, record, method, property, event; partial class support, XML doc preservation (MINE-CSHARP)
- **.NET solution/project awareness** — `.sln` and `.csproj` parsing with project references, package references, target frameworks; queryable via KG (MINE-DOTNET)
- **F#, VB.NET, XAML mining** — `.fs`/`.fsi`, `.vb`, `.xaml` with structured symbol extraction and code-behind linking (MINE-DOTNET, MINE-XAML, MINE-XAML-NAME-ATTR)
- **Cross-project symbol relationships** — interface implementations, inheritance, type usage stored as KG triples (DOTNET-SYMBOL-GRAPH)
- **C# multi-line base-type declarations** — `class Foo :\n    IBar, IBaz` now parsed correctly (DOTNET-CS-MULTILINE-BASE)
- **6 architecture MCP tools** — `find_implementations`, `find_references`, `show_project_graph`, `show_type_dependencies`, `explain_subsystem`, `extract_reusable` (MCP-ARCH-TOOLS, ARCH-RETRIEVAL, LOGIC-EXTRACTION)
- **Python type extraction to KG** — class inheritance and ABC/Protocol implementations (PY-TYPE-KG)
- **`mine-all` command** — batch mine all projects in a parent directory (MINE-MULTI)
- **`--watch` flag** — auto-incremental re-mining on file changes via watchdog (MINE-WATCH)
- **Auto-organize by .NET structure** — `.sln` creates wing, `.csproj` maps to room (REPO-STRUCTURE-DEFAULTS)
- **.NET benchmark suite** — 20-query R@5/R@10 benchmark targeting CleanArchitecture (BENCH-DOTNET)

### Fixed
- `find_implementations` now includes Python ABC/Protocol subclasses (FIND-IMPL-INHERITS)
- `.gitignore` patterns respected in `--watch` mode (MINE-WATCH-GITIGNORE-CACHE)

### Stats
- 27 MCP tools (was 18)
- 1002 tests (was 527)

## 2026-04-19 · REPO-STRUCTURE-DEFAULTS

Auto-organize wings/rooms by .NET solution/project structure: mining a repo with `.sln` files now creates a wing named after the solution and maps each `.csproj` to a room, using KG project info for defaults and supporting configurable folder-based room detection.

## 2026-04-18 · FIND-IMPL-INHERITS

Fix `mempalace_find_implementations` to include Python ABC/Protocol subclasses: when the queried interface is itself abstract (has an outgoing `implements → ABC/ABCMeta/Protocol` edge), incoming `inherits` triples are now included alongside `implements` triples, so concrete subclasses are returned instead of an empty list.

## 2026-04-18 · MINE-WATCH

Add `--watch` flag to `mempalace mine` for auto-incremental re-indexing: uses `watchdog` to monitor file changes, debounces updates (5s), and only re-indexes modified files — keeping the palace in sync automatically with low CPU overhead when idle.

## 2026-04-18 · PY-TYPE-KG

Add Python type extraction to the knowledge graph in `miner.py`: class inheritance (`class Foo(Bar)` → `extends` triple) and ABC/Protocol implementations are now extracted for Python codebases, making architecture retrieval tools (`find_implementations`, `find_references`, `show_type_dependencies`, `extract_reusable`) functional for Python projects.

## 2026-04-18 · MINE-MULTI

Add `mempalace mine-all <parent-dir>` command for batch multi-project mining: scans immediate subdirectories for project markers (`.git`, `pyproject.toml`, `package.json`, `*.sln`, `go.mod`, `Cargo.toml`, `go.sum`), mines each detected project into its own wing, and reports per-project results with a summary table.

## 2026-04-18 · LOGIC-EXTRACTION

Add `mempalace_extract_reusable` MCP tool: classifies transitive dependencies of a symbol/subsystem as core, platform-specific, or glue, and identifies the minimal public interface needed for safe extraction.

## 2026-04-18 · ARCH-RETRIEVAL

Add `mempalace_explain_subsystem` MCP tool: combines semantic search with KG traversal to answer "how does this subsystem work?" queries, returning entry points, extracted symbols, and expanded relationships.

## 2026-04-18 · MCP-ARCH-TOOLS

Add 4 architecture-oriented MCP tools for .NET type analysis: `mempalace_find_implementations`, `mempalace_find_references`, `mempalace_show_project_graph`, and `mempalace_show_type_dependencies`.

## v1.2.0 — 2026-04-17

Published release for the dated entries below, from SKILLS-HOOKS through
FIX-LANCE-CORRUPT.

## 2026-04-17 · SKILLS-HOOKS

Add Claude Code skills and hooks: 12 skills (`/start`, `/status`, `/verify`, `/palace-health`, `/task-plan`, `/task-hardening`, `/doc-refresh`, `/ship`, `/release`, `/entropy-gc`, `/mine`, `/bench`), 3 shared modules (mode-classification, task-state, commit-checkpoint), Codex review integration, pre-commit verification gate, and edit logging hooks.

## 2026-04-17 · BENCH-DOTNET

Add .NET benchmark suite: `benchmarks/dotnet_bench.py` measures R@5/R@10 retrieval quality on C#/.NET repositories, validates symbol extraction accuracy, and reports embedding/query timing. Integrated with CI for regression detection.

## 2026-04-17 · MINE-XAML

Add XAML and WPF code-behind linking support: `.xaml` files are mined with control hierarchy extraction; `x:Name` references link to code-behind `.xaml.cs` files via KG triples; resource dictionaries and style references are indexed.

## 2026-04-17 · DOTNET-SYMBOL-GRAPH

Cross-project symbol relationships via KG: interface implementations, inheritance, and type usage references are now detected during .NET mining and stored as KG triples, enabling `mempalace_kg_query` to surface all implementers or subclasses of a given type across projects.

## 2026-04-17 · MINE-DOTNET

Add .NET ecosystem support to code miner: F# (`.fs`, `.fsi`), VB.NET (`.vb`), project files (`.csproj`, `.fsproj`, `.vbproj`), and solution files (`.sln`) are now mined with structured symbol extraction and KG triples for project dependencies, package references, and solution structure.

## 2026-04-17 · MINE-CSHARP

Add C# language support to code miner: `.cs` files are now mined with structured symbol extraction for classes, interfaces, structs, enums, records, methods, properties, fields, constructors, and events; namespaces, partial classes, attributes, XML doc comments, and nested types with generic constraints are handled correctly.

## 2026-04-17 · MINE-KOTLIN

Add Kotlin language support to code miner: `.kt` and `.kts` files are now mined with structured symbol extraction for classes, objects, interfaces, functions, properties, data classes, sealed classes, enums, companion objects, extension functions, and coroutine/DSL constructs.

## 2026-04-17 · MINE-JAVA-SMART

Add smart symbol extraction for Java: classes, interfaces, enums, records, methods, fields, and annotations are now extracted as structured drawers instead of plain chunks; generics, inner classes, and annotation types are handled correctly.

## 2026-04-17 · CODE-SEARCH-LANG-PROSE

Add markdown, text, and csv to `SUPPORTED_LANGUAGES` so `code_search(language="markdown"|"text"|"csv")` validates and filters correctly instead of returning an error.

## 2026-04-16 · STORAGE-AUTO-BACKUP

Auto-backup palace before risky operations: `safe_optimize` triggers a backup by default, `backup list` and `backup schedule` subcommands added, and `auto_backup_before_optimize` is enabled out-of-the-box.

## 2026-04-16 · FIX-LANCE-CORRUPT

Detect and recover from missing LanceDB fragment files: `safe_open_table` probes the table with a count query on open and rolls back to the last clean version automatically when fragment corruption is detected.

## v1.1.1 — 2026-04-14

Published patch release for the MINE-DEVOPS-INFRA entry below.

## 2026-04-14 · MINE-DEVOPS-INFRA

Add DevOps/infrastructure file support to the miner: Terraform (`.tf`, `.tfvars`, `.hcl`), Dockerfiles, Makefiles, Helm templates (`.tpl`), Ansible Jinja2 templates (`.j2`, `.jinja2`), and general config files (`.conf`, `.cfg`, `.ini`) are now scanned and indexed.

## v1.1.0 — 2026-04-14

Published release for the dated entries below, from
STORE-CHROMA-DELETE-WING-LIMIT through CODE-TREESITTER-INFRA.

## 2026-04-14 · STORE-CHROMA-DELETE-WING-LIMIT

`ChromaStore.delete_wing` now calls `self.get()` instead of `self._col.get()`, so the `limit=10000` wrapper applies. Wings with more drawers than ChromaDB's default page size were silently partially deleted. (ChromaDB is deprecated; cleanup only.)

## 2026-04-14 · STORE-REMOVE-CHROMA-DEFAULT

ChromaStore isolated into `mempalace/_chroma_store.py` with lazy import — ChromaDB is no longer imported unless `.[chroma]` is installed and explicitly selected. Reduces default import time and dependency surface.

## 2026-04-14 · STORE-WHERE-ARROW-OPS

`_where_to_arrow_mask` now handles operator dicts (`$gt`, `$gte`, `$lt`, `$lte`, `$ne`, `$in`) in LanceDB filter translation. Previously only equality filters were supported; comparison and set-membership queries silently returned incorrect results.

## 2026-04-14 · CODE-SEARCH-LANG-CPP

C/C++ language support: `.c`, `.h`, `.cpp`, `.cc`, `.cxx`, `.hpp`, `.hxx` extensions recognized by the miner with struct/enum/union/typedef/function symbol extraction for C and class/struct/enum/function extraction for C++. `code_search(language="c")` and `code_search(language="cpp")` now work.

## 2026-04-14 · CODE-SEARCH-LANG-CONFIG

`yaml`, `json`, and `toml` added to `SUPPORTED_LANGUAGES` in searcher.py so `code_search(language="yaml")` etc. return results. These file types were already mined but not filterable by language.

## 2026-04-14 · CODE-SYMBOL-META-GO-TYPES

Go symbol extraction now captures scalar types (`type Foo int`), function types (`type Handler func(...)`), and type aliases (`type ID = string`) in addition to struct/interface/func declarations.

## 2026-04-14 · MINE-EAGER-EMBED-INIT

Embedding model is now loaded eagerly during `MinerConfig` init instead of lazily on first chunk. Prevents a multi-second stall mid-mining when the model loads for the first time.

## 2026-04-14 · CODE-SMART-CHUNK-VAR-BOUNDARY

Non-exported `var` and `let`/`const` declarations at module scope added to `TS_BOUNDARY`, so top-level JS/TS variable declarations start a new chunk instead of being merged into the preceding function.

## 2026-04-14 · LANG-DETECT-GO-VAR-BODY

Removed `var\s+\w+` from `GO_BOUNDARY` — it was matching `var` declarations inside function bodies, causing mid-function chunk splits. Go var blocks are now only boundaries at the package level via `var (` syntax.

## 2026-04-14 · LANG-DETECT-NODEJS-SHEBANG

`detect_language` now recognizes `#!/usr/bin/env node` and similar Node.js shebangs, mapping them to `javascript`. Previously, Node.js scripts without a `.js` extension were classified as unknown.

## 2026-04-14 · CODE-TREESITTER-TS

Tree-sitter AST-aware TypeScript/JavaScript/TSX/JSX chunking: extracts function/class/method/export/import boundaries from the AST; falls back to regex when tree-sitter grammars are unavailable.

## 2026-04-14 · STORE-BACKUP-RESTORE

Add `mempalace backup` and `mempalace restore` CLI commands: backup creates a .tar.gz of the LanceDB lance/ directory plus knowledge_graph.db and a metadata.json (drawer count, wing list, timestamp, version, backend); restore extracts into the palace path with an optional --force flag to overwrite.

## 2026-04-14 · CODE-TREESITTER-EXPAND

Tree-sitter AST-aware Go and Rust chunking: extracts func/type/var/const boundaries for Go and fn/struct/enum/trait/impl/mod boundaries for Rust; falls back to regex when grammars are unavailable.

## 2026-04-14 · CODE-TREESITTER-PYTHON

Tree-sitter AST-aware Python chunking: extracts function/class/method boundaries from `function_definition`, `class_definition`, and `decorated_definition` nodes; falls back to regex when py-tree-sitter is unavailable.

## 2026-04-14 · CODE-TREESITTER-INFRA

Tree-sitter optional infra: `.[treesitter]` extra, grammar download/cache, parser init, and automatic regex fallback when py-tree-sitter is absent or grammar unavailable.

## v1.0.0 — 2026-04-13

First public release of **mempalace-code**, a code-first fork of
[MemPalace/mempalace](https://github.com/MemPalace/mempalace) (then
`milla-jovovich/mempalace`).

### Storage — LanceDB rewrite

- **LanceDB backend** replaces ChromaDB as the default. Crash-safe columnar Arrow storage, no server required.
- **Automatic schema migration** — palaces created by older versions are upgraded transparently on open. No manual migration commands needed.
- **NULL-safe migration defaults** — `CAST('' AS string)` prevents null corruption in existing rows during schema evolution.
- **Table handle reload** after migration — fixes "missing fields" error on multi-drawer writes to migrated palaces.
- ChromaDB retained as optional `[chroma]` extra (deprecated).

### Code mining

- **Language-aware structural chunking** — Python, TypeScript/JavaScript, Go, Markdown. Splits at function/class/type boundaries, not arbitrary line counts.
- **Language detection** — file extension + shebang + content heuristics. 20+ languages recognized.
- **Symbol metadata extraction** — `symbol_name`, `symbol_type`, `language` on every chunk. Enables code-search filtering.
- **Incremental re-mining** — content-hash based. Only changed files are re-chunked. `--full` flag forces rebuild.
- **Batch embedding with upsert** — deduplicates on write, idempotent re-mines. Batched writes reduce LanceDB overhead on large projects.

### MCP tools (18 tools)

- **`mempalace_code_search`** — filter by language, symbol name/type, file glob. Returns symbol metadata.
- **`mempalace_add_drawer`** — now writes `chunker_strategy: "manual_v1"` provenance for backup/restore filtering.
- **`mempalace_delete_wing`** — delete all drawers in a wing.
- AAAK dialect tool removed from default MCP exposure (code preserved, dormant).

### Export / Import

- **`mempalace export`** — JSONL dump with `--only-manual` filter (preserves drawers the miner can't regenerate).
- **`mempalace import`** — restore from JSONL with dedup, dry-run, wing override.
- Streaming via `iter_all()` — no full-table memory load.

### CLI

- **`mempalace init`** — downloads embedding model (~80 MB) explicitly during setup.
- **`mempalace fetch-model`** — pre-download the model for offline use.
- **`mempalace mine --full`** — force full rebuild instead of incremental.
- **`mempalace export / import`** — backup and restore commands.
- **`mempalace diary write / read`** — agent session journals.

### Knowledge graph

- Temporal entity-relationship triples in local SQLite.
- `kg_add`, `kg_query`, `kg_invalidate`, `kg_timeline`, `kg_stats` — all via MCP.

### Quality

- **419 tests** across 15 test files. Every feature acceptance-gated.
- Schema migration regression tests (multi-write, NULL safety, partial migration).
- Storage edge-case tests ($in operator, empty IDs, comparison operators).
- Export/import round-trip tests with dedup verification.

### Docs

- `docs/AGENT_INSTALL.md` — decision-tree runbook for agent-driven installation.
- `docs/UPSTREAM_HARDENING.md` — full audit of upstream claims vs fork status.
- `docs/BACKUP_RESTORE.md` — backup workflow for manual drawers.
- `docs/OFFLINE_USAGE.md` — offline operation guide.
- `benchmarks/BENCHMARKS.md` — methodology caveats for upstream benchmark numbers.

### Upstream issues addressed

- [#469](https://github.com/MemPalace/mempalace/issues/469) — ChromaDB version-cliff data deletion → LanceDB, no version-cliff risk.
- [#524](https://github.com/MemPalace/mempalace/issues/524) — Silent ONNX model download → explicit `mempalace init` + `fetch-model`.
- [#27](https://github.com/MemPalace/mempalace/issues/27) — Unverifiable 100% R@5 claim → removed. AAAK "lossless" claim → labeled lossy.

### License

Changed from MIT to Apache 2.0 for trademark protection and attribution requirements.
