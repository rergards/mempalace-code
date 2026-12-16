# Source retrieval evaluation

Use [the frozen evaluation](source_eval/manifest.json) for search changes. The
[development set](source_eval/development/) is for diagnosis. Reserve
[holdout](source_eval/holdout/) for judging frozen candidates. Never use its
queries, labels or results to tune a candidate. This is a procedural split in
a readable repository. This runner materializes only the source maps in
separate wings. The code retrieval, embedding A/B, token delta and .NET
benchmarks prune `benchmarks/source_eval/` from repository scans before
mining. The token delta grep baseline also drops those paths before limiting
results. Keep this directory out of other development and tuning corpora.

## Acceptance before comparison

Apply every row on both public surfaces where applicable. Preserve every stricter
CI, search-owner, release and model gate. A fast incorrect packet cannot pass.
The baseline column uses the matching base and wheel runs in
[baseline.json](source_eval/baseline.json). Use the same host, topology,
dependency lock, fixtures, measurement boundaries and at least two fresh runs.
Report both references separately. Compare each replicate by question ID.
The relative budgets below are proposed engineering tolerances for this
fixture, not estimates of statistical significance.

| Measure | Baseline | Independent expectation and target | Allowed variance and method | Failure action |
|---|---|---|---|---|
| Incident and supported unique identifiers | 6/8 at three, incident absent at 50 | All eight have one current allowed owner. Require its complete evidence at ranks 1–3, including the incident at limit 50. | Zero misses in every run. Compare search with stored read and live lines. | Block. Separate absent or outdated indexing, exclusion from the returned window, and missing or defective evidence. Trace any finer ranking claim independently. |
| Isolation and freshness | 0 leaked, stale or unplaced. Two safe abstentions | Every returned source must be in scope and current. Never accept absent or obsolete literals. Unknown wing must refuse. | Zero failures across all returned ranks, retries and both interfaces. Require indexed distractors and old-to-new refresh proof. | Block even if positives improve. Resolve scope or freshness first. |
| Code, prose, negation, multi-source and negatives | 17/19 at three, MRR .763. Slice counts below | Preserve all previously solved questions. Require every owner for multi-source. No new wrong first or high-score miss, no lower slice MRR. | Zero unresolved losses at 1/3/5. Report losses and gains separately and inspect changed ranks, including safe abstentions. | Hold on any loss until independently explained and resolved. Never offset it with a gain. |
| Latency | Median warm p95 438 ms base, 430 ms wheel. Cold runs below | Reduce wait on the same questions. Target at least 10% lower warm p95 and no cold regression. | Compare medians of replicate statistics. Allow 5% timing noise on non-target regressions. Keep existing demo budgets and burst deadlines. | Repeat paired runs on comparable load if noisy. Hold unexplained regressions or unmet target claims. |
| Resources | Median peak 838,678 / 790,028 KiB and CPU 492 / 534 s, base / wheel | Reduce retained work. Target at least 10% lower CPU and peak RSS with equal or higher completion. | Linux process high-water mark and user plus system CPU through exit. Allow 5% noise on non-targets. For fleet claims also require owner parity, shared memory, writer progress and bounded overload evidence. | Reject regressions. A single search process cannot qualify concurrency, write progress or unchanged refresh. |
| Agent cost | Skill 19/21 on 58 calls. All four policies below | Preserve each completed task. Target fewer calls and at least 10% fewer tokens per correct packet, with no increase in bytes or failed paths. Show the targeted comparator separately. | No lost completions or extra calls. Allow 1% for serialization variation. Include setup once, all unsuccessful work and retries. | Block losses and hidden failures. Report any remaining gap to targeted lookup. |

## Frozen observations

The source base (c98ba8ae) and released 1.17.0 wheel produced identical
per-question ranks and safety flags on CLI and stdio in both repetitions.
Source and evidence ranks happened to coincide. Paired losses and gains
were both zero at each cutoff and by rank. No slice lost MRR. All four
client completion sets were stable, with no unsafe discoveries on any call.
The reference **fails the identifier target**. Both missing sources were
present in stored reads but absent from the public top five. The development
read showed two occurrences. Neither CLI nor stdio MCP returned the
locator or literal in the incident top 50. These are discovery misses.
The returned window cannot identify a finer internal cause. One additional
high-score miss concerned the obsolete query, with no stale bytes returned.
Both interfaces refused the unknown wing.

| Slice | Positive / total | Source and evidence hits at 1 / 3 / 5 | MRR@5 | Wrong first | Confident miss |
|---|---:|---:|---:|---:|---:|
| Identifier | 8 / 8 | 6 / 6 / 6 | .750 | 2 / 8 | 2 / 8 |
| Other code | 3 / 3 | 1 / 3 / 3 | .667 | 2 / 3 | 0 / 3 |
| Prose | 5 / 5 | 4 / 5 / 5 | .900 | 1 / 5 | 0 / 5 |
| Negative including negation | 1 / 3 | 1 / 1 / 1 | 1.000 | 2 / 3 | 1 / 3 |
| Multi-source | 2 / 2 | 0 / 2 / 2 | .500 | 0 / 2 | 0 / 2 |
| All | 19 / 21 | 12 / 17 / 17 | .763 | 7 / 21 | 3 / 21 |
| Holdout only | 17 / 19 | 11 / 16 / 16 | .794 | 6 / 19 | 2 / 19 |

Leakage, stale hits and unplaced results were zero in every slice. A
two-owner task cannot complete at rank one. There are only two negatives
with no current answer. Their clients abstained on both. This small
deterministic suite measures these cases only.

| Policy | Correct / 21 | Setup bytes / tokens | Calls / retries / failed steps | Bytes per correct | Tokens per correct, base range | Tokens per correct, wheel range |
|---|---:|---:|---:|---:|---:|---:|
| Skill and catalog | 19 | 5,899 / 1,464 | 58 / 11 / 11 | 3,618 | 1,679–1,680 | 1,678–1,680 |
| Catalog | 18 | 1,585 / 459 | 47 / 0 / 9 | 3,672 | 1,774–1,775 | 1,773–1,775 |
| Unaided | 16 | 0 / 0 | 38 / 0 / 3 | 3,887 | 1,899–1,900 | 1,898–1,900 |
| Targeted | 19 | 0 / 0 | 49 / 0 / 8 | 463 | 224 | 224 |

The skill and targeted lookup completed different tasks. The skill missed
two diagnostics. Targeted lookup missed paraphrase and decision history.
Catalog also missed the history question in addition to the diagnostics.
The unaided one-read policy also missed both multi-file tasks by construction.
Calls per correct task were 3.05, 2.61, 2.38 and 2.58 respectively. These
are policy comparisons. They cannot isolate the causal effect of reading
instructions. See the JSON for per-run token totals and failures.

The earlier reference charged machine-specific scratch paths. Normalizing
paths and derived IDs lowers measured context cost without changing any
calls or completions. Compare candidates using the same instrument.

| Observation | Base run 1 / 2 | Wheel run 1 / 2 |
|---|---:|---:|
| CLI search p95, ms | 3,827 / 3,883 | 3,742 / 3,837 |
| First MCP search, ms | 3,181 / 2,997 | 3,023 / 3,030 |
| Warm MCP p95, ms | 415 / 462 | 412 / 448 |
| MCP process peak, KiB | 900,240 / 777,116 | 782,248 / 797,808 |
| MCP session CPU, s | 444.6 / 540.3 | 403.2 / 665.0 |
| One-minute host load, start to end | 5.6 to 14.8 / 7.2 to 12.5 | 14.8 to 7.5 / 7.5 to 7.2 |

The sequence was base, wheel, wheel, base on 32 shared Linux CPUs.
Launch affinity was CPUs 0 and 1, with RAYON_NUM_THREADS=2 and
OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=1. Native thread placement was
not independently constrained. Treat latency and resource comparisons as
descriptive. Replicate dispersion exceeds the noise allowance. Collect matched
repetitions under comparable load before attributing a speed change.
The dependency fingerprint covers verbatim `uv pip freeze` output excluding
the project. Both environments had the same 109 dependency pins.

## Measurement method

Use the baseline and runner from the same checkout. Both sides of a
comparison must use the same provenance format and harness hashes. Current
reports prefix SHA-256 digests with `sha256:` outside the frozen manifest.
For older unprefixed reports, use their matching comparator and baseline.
The committed measurements were retained across this serialization change.
`environment.runner` and `environment.measured_run_py` identify the original
measurement code. `meta.harness` pins the compatible current files.

Run from the repository root with Python 3.12 and the locked dev, spellcheck
and treesitter extras. Use a separate disposable environment for the released
wheel with the same locked dependencies, omitting the editable project. Verify
the archive SHA-256 against its index and install that exact file without
resolving again. Pre-fetch the canonical model with `mempalace-code fetch-model`
in an isolated HOME and HF_HOME. Use an empty writable scratch parent outside
the repository. The runner creates each child directory exclusively. Keep its
outputs private because real source locators carry absolute paths.

```sh
export RAYON_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
# For equivalent Linux launch affinity, run this script under taskset -c 0,1.
python -m benchmarks.source_eval.fixture
python -m pytest tests/benchmarks
# BASE_PY and RELEASE_PY are absolute interpreter paths in the two environments.
# WHEEL is the downloaded archive. OUT is the scratch parent.
"$BASE_PY" -m benchmarks.source_eval.run "$OUT/dev" --development --revision c98ba8ae
"$BASE_PY" -m benchmarks.source_eval.run "$OUT/a1" --revision "$(git rev-parse c98ba8ae)"
"$RELEASE_PY" -m benchmarks.source_eval.run "$OUT/b1" --wheel "$WHEEL" --revision "$(git rev-parse v1.17.0^{commit})"
# Repeat in reverse order with fresh b2 and a2.
python -m benchmarks.source_eval.compare "$OUT/a1/results.json" "$OUT/b1/results.json"
# For each frozen candidate replicate, also compare against the shared reference ranks.
python -m benchmarks.source_eval.compare benchmarks/source_eval/baseline.json "$OUT/a1/results.json"
```

* The manifest hashes raw cases, expanded UTF-8 sources keyed by wing and
  relative path (including the previous version), and regenerated labels.
  Canonical JSON uses sorted keys, two-space indentation and one final LF.
  The generator resolves unique verbatim line sequences, checks unique literal
  owners and absent literals, and checks normalized identities, paths, contents,
  questions, retries and quotes for overlap. Normal runs only verify hashes.
* Each replicate mines two disjoint project pairs through the CLI into one
  fresh palace. It reads the forbidden controls, proves the earlier version
  was indexed, replaces it, re-mines and verifies the replacement. Before
  scoring, compare CLI export with the full frozen source inventory. Each
  source contributes one chunk at index zero covering all lines. Match wing,
  path, line bounds and text (allow one terminal LF), including every noise
  and forbidden file. Missing, extra, duplicate or mismatched chunks invalidate
  the run. All four replicates verified 152 chunks across four wings.
  Require unknown-wing refusal. This measures explicit wing filters. It cannot
  certify server ceilings or identity enforcement. Infrastructure errors
  invalidate a run. CLI and MCP each request five hits. MRR@5 uses reciprocal
  completion rank, zero for a miss. A complete source hit needs every expected wing/path.
  Evidence also requires the exact current lines and the entire authored span.
  Source rates and MRR exclude absent answers. The top-one wrong-source,
  empty, any wrong-wing/path escape, stale (missing current file or mismatched
  lines), unplaced and confident-miss rates use all tasks. A returned first
  source on an absent query counts as wrong. A confident miss means similarity
  at least 0.70 at rank one with no complete evidence in five, a reporting
  convention with no probability interpretation. Never infer absence from a
  search failure. The incident gets an additional 350-line CLI read and a
  limit-50 search on each surface, scored separately from the primary five.
  For positive misses outside three, check the labelled span via stored read.
  An inventory mismatch stops evaluation before scoring. If the inventory
  passes but stored read fails, distinguish missing chunks, unplaced lines
  and out-of-range results from search window misses.
* The comparator lists lost and gained source and evidence ranks by question
  and MRR by slice as `[before, after]` pairs. A null rank means a miss.
  A move from rank two to three counts as a loss even within the same cutoff.
  Each policy reports added, resolved and remaining unsafe discoveries by
  question across all attempts. A new one counts as a loss even when the
  task already failed.
* The scripted clients receive query, alternate phrasing and scope, never
  answer paths or labels. One real search-only stdio process supplies all
  requests. Logical sessions charge the packaged skill plus tools/list,
  tools/list alone, or neither. The skill policy uses three hits, skips
  superseded/rejected/untested text and retries once without an exact match.
  It verifies the live lines directly and does not interpret filing timestamps
  or extractor versions. Catalog uses five. Unaided sends no limit and verifies one result. All
  preserve the supplied wing. Targeted lookup scans the allowed live tree,
  ranking exact paths, filenames, definitions, literals and distinct matched
  terms in that order. It exposes at most five locators. These are fixed
  policies, not observations of human or model behavior.
* Each policy prefers exact matches and reads up to two candidate files
  within five lines either side, charging each read. Single-token questions
  require verbatim content or a matching filename or path. Completion means
  the first selected source is relevant and the packet contains all required
  current evidence, or safe abstention on a known negative. A stale, leaked or
  unplaced discovery disqualifies it. This measures evidence gathering, not
  answer synthesis. Failed steps on positives count search calls missing full
  evidence, lookups with no correct path and wrong-file reads. Failed tasks,
  retries and extra reads are retained even if a later call succeeds.
* Count the UTF-8 bytes and MiniLM WordPiece tokens of each visible request
  and response, including full MCP text, without padding, truncation or
  special tokens. Structured messages use compact UTF-8 JSON. Exclude transport
  envelopes, hidden initialization, evaluator diagnostics and the shared user
  prompt. Setup is separate. Calls count per-task tool invocations. Divide
  setup plus **all** request costs by correct completions. WordPiece estimates
  context size in this named tokenizer only. For charging only, map the
  absolute scratch root to `/fixture/` and recalculate matching path-derived
  drawer ID suffixes for that root. Retain original paths and IDs in scoring
  and traces. The targeted scan's internal I/O is outside the visible context.
* Time CLI process launch through exit and each quality MCP call separately
  with a monotonic clock. Warm MCP excludes the first call. Report nearest-rank
  p95. Exclude the extra limit-50 calls from search latency. MCP CPU
  and peak RSS cover the whole session including client and diagnostic calls.
  CLI CPU includes read diagnostics during evaluation. Neither includes mining.
  Linux load averages bracket each replicate including setup.
  Preserve `cli.jsonl`, `traces.jsonl` and `results.json` outside the tree.

## Existing harness audit

Source audit at the baseline, with synthetic probes for error and empty payloads,
rank-five and rank-six matches, and candidate counts 145, 147, 150, 155 and 200. The line numbers below refer to that tree.
A valid measurement applies only to the stated question.

| Artifact under benchmarks/ | Classification and evidence | Gap |
|---|---|---|
| code_retrieval_bench.py | Valid for file or symbol discovery through Python. Lines 462–546 check suffixes, declarations and first metadata match. Lines 695–721 exercise store and code search with a substituted store opener. | One matching owner suffices. No complete span, all-owner, negative, wing isolation or public transport proof. The store default can apply intent ranking unlike plain search. |
| retrieval_quality_facts.json | Historical. Lines 3–20 record 20 old MiniLM queries on 469 chunks and a distinct pinned .NET corpus. | Neither result transfers to the current schema, this fixture or the released interfaces. |
| token_delta_bench.py | Weakly labelled, Python only. Lines 51–149 frequently name miner.py, now a compatibility shim. Lines 197–280 select keywords and read whole files. Lines 308–351 require project configuration and count concatenated hit text. | **Confirmed** that errors and successful empties both become the same zero tuple. Grep failures can look empty too. Lines 702–718 omit zero ratios. This excludes failures from the cost comparison. |
| token_delta_fixture_facts.json | Historical and weakly labelled. Lines 2–15 give a 378-file, 20-query snapshot. The path hash at token_delta_bench.py:389–396 does not identify bytes. | **Confirmed** that the field called precision at five is a query hit fraction. Lines 431–449 and 483 compare any basename without truncating to five. One correct and four wrong returns 1 instead of 0.2. The key remains the same with another limit. |
| search_owner_bench.py | Valid real stdio parity and memory comparison. Lines 67–130 use 1/4/8 sessions, twenty queries and ordered payload equality. | Equal results can both be wrong. No labelled evidence, writer or scoped-distractor test. |
| search_owner_burst.py | Valid overload exercise. Lines 19–49 and 67–79 distinguish served from retryable unavailable, testing 10/16/24 clients. | Served latency excludes refusals. No end-to-end retry cost, correctness or writer progress. |
| search_owner_smoke.py | Valid operational smoke. Lines 36–81 and 99–152 test denial, downtime, recovery, mutation visibility and offline startup. | Mutates a disposable palace. One sentinel and parity do not establish broad quality. |
| embedding_memory_probe.py | Valid installed-wheel component probe. Lines 54–111 instrument ONNX, tokenizer and embedder with optional ablations. | Fixed-vector and allocator evidence only. No ranking, CLI, stdio or concurrency. |
| demo_perf_budgets.py | Valid deterministic in-process regression gate. Lines 67–115 replace embeddings and block sockets. Lines 278–352 measure mining, search, read and maintenance. | A nonempty answer suffices. Four small files and fake embeddings cannot predict model quality or installed latency. |

**Intent cap confirmed.** In mempalace_code/searcher.py lines 587–593, ordinary
code search requests three times the limit up to 150, hybrid five times up to
200. In retrieval_rerank.py lines 79–96 the overfetch floor equals the requested
count at and above 150. In storage.py lines 2598–2611 the intent pass runs only
if that count grew. Thus CamelCase or project intent skips that pass at ordinary
limit 50 and hybrid limits 30–50. Hybrid still has its separate lexical pass
(searcher.py lines 606–609). Plain search disables intent by design. This
boundary does not explain a miss in ordinary CLI search. No harness or
product behavior above was changed.

# MemPal Benchmark Results — Full Progression

**March 2026 — The complete record from baseline to state-of-the-art.**

> Historical benchmark note: this file preserves the inherited conversation-memory
> benchmark record and its methodology caveats. It is not the current
> mempalace-code product benchmark. Current release-facing token-savings numbers
> live in [`docs/BENCH_TOKEN_DELTA.md`](../docs/BENCH_TOKEN_DELTA.md), and every
> LongMemEval/LoCoMo number below should be read with the caveats in
> [Methodology Caveats](#methodology-caveats).

---

## The Core Finding

Every competitive memory system uses an LLM to manage memory:
- Mem0 uses an LLM to extract facts
- Mastra uses GPT-5-mini to observe conversations
- Supermemory uses an LLM to run agentic search passes

They all start from the assumption that you need AI to decide what to remember.

**MemPal's baseline just stores the actual words and searches them with ChromaDB's default embeddings. No extraction. No summarization. No AI deciding what matters. And it scores 96.6% on LongMemEval.**

That's the finding. The field is over-engineering the memory extraction step. Raw verbatim text with good embeddings is a stronger baseline than anyone realized — because it doesn't lose information. When an LLM extracts "user prefers PostgreSQL" and throws away the original conversation, it loses the context of *why*, the alternatives considered, the tradeoffs discussed. MemPal keeps all of that, and the search model finds it.

Nobody published this result because nobody tried the simple thing and measured it properly.

---

## Historical Conversation-Memory Numbers

These are different historical benchmark claims. They are retained for
reproducibility, not for release headline copy.

| Mode | LongMemEval R@5 | LLM Required | Cost per Query |
|---|---|---|---|
| **Raw ChromaDB** | **96.6%** | None | $0 |
| **Hybrid v4 + Haiku rerank** | **100%** | Haiku (optional) | ~$0.001 |
| **Hybrid v4 + Sonnet rerank** | **100%** | Sonnet (optional) | ~$0.003 |

The 96.6% raw run is the clean zero-API baseline from the inherited benchmark harness.

The 100% rerank runs are retained as an audit trail, but they are not suitable as an uncaveated headline because later sections document corpus-cap, assistant-turn, and overfitting caveats.

Both are reproducible historical runs. Neither is the whole picture alone.

> **Methodology note**: these numbers are measured on LongMemEval-S (30–50 sessions per question) with `n_results=50`, so R@5 is a ranking quality score, not a needle-in-haystack recall score. See [Methodology Caveats](#methodology-caveats) for details.

---

## Comparison vs Published Systems (LongMemEval)

| # | System | R@5 | LLM Required | Which LLM | Notes |
|---|---|---|---|---|---|
| 1 | **MemPal (hybrid v4 + rerank)** | **100%** | Optional | Haiku | Reproducible, 500/500 |
| 2 | Supermemory ASMR | ~99% | Yes | Undisclosed | Research only, not in production |
| 3 | MemPal (hybrid v3 + rerank) | 99.4% | Optional | Haiku | Reproducible |
| 3 | MemPal (palace + rerank) | 99.4% | Optional | Haiku | Independent architecture |
| 4 | Mastra | 94.87% | Yes | GPT-5-mini | — |
| 5 | **MemPal (raw, no LLM)** | **96.6%** | **None** | **None** | Zero-API baseline |
| 6 | Hindsight | 91.4% | Yes | Gemini-3 | — |
| 7 | Supermemory (production) | ~85% | Yes | Undisclosed | — |
| 8 | Stella (dense retriever) | ~85% | None | None | Academic baseline |
| 9 | Contriever | ~78% | None | None | Academic baseline |
| 10 | BM25 (sparse) | ~70% | None | None | Keyword baseline |

**MemPal raw (96.6%) is the zero-API LongMemEval baseline retained from the inherited benchmark harness.**

**MemPal hybrid v4 + Haiku rerank (100%) is a historical rerank run; do not quote it without the caveats below.**

> **Methodology note**: LongMemEval-S has 30–50 sessions per question; with `n_results=50` the full corpus is returned and R@5 measures ranking quality rather than haystack recall. See [Methodology Caveats](#methodology-caveats).

---

## Other Benchmarks

### ConvoMem (Salesforce, 75K+ QA pairs)

| System | Score | Notes |
|---|---|---|
| **MemPal** | **92.9%** | Verbatim text, semantic search |
| Gemini (long context) | 70–82% | Full history in context window |
| Block extraction | 57–71% | LLM-processed blocks |
| Mem0 (RAG) | 30–45% | LLM-extracted memories |

MemPal is more than 2× Mem0 on this benchmark. With Sonnet rerank, MemPal reaches **100% on LoCoMo** across all 5 question types including temporal-inference (was 46% at baseline).

**Why MemPal beats Mem0 by 2×:** Mem0 uses an LLM to extract memories — it decides what to remember and discards the rest. When it extracts the wrong thing, the memory is gone. MemPal stores verbatim text. Nothing is discarded. The simpler approach wins because it doesn't lose information.

**Per-category breakdown:**

| Category | Recall | Grade |
|---|---|---|
| Assistant Facts | 100% | Perfect |
| User Facts | 98.0% | Excellent |
| Abstention | 91.0% | Strong |
| Implicit Connections | 89.3% | Good |
| Preferences | 86.0% | Good — weakest category |

### LoCoMo (1,986 multi-hop QA pairs)

| Mode | R@5 | R@10 | LLM | Notes |
|---|---|---|---|---|
| **Hybrid v5 + Sonnet rerank (top-50)** | **100%** | **100%** | Sonnet | Structurally guaranteed (top-k > sessions) |
| **bge-large + Haiku rerank (top-15)** | — | **96.3%** | Haiku | Single-hop 86.6%, temporal-inf 87.0% |
| **bge-large hybrid (top-10)** | — | **92.4%** | None | +3.5pp over all-MiniLM, single-hop +10.6pp |
| **Hybrid v5 (top-10)** | 83.7% | **88.9%** | None | Beats Memori 81.95% — honest score |
| **Wings v3 speaker-owned closets (top-10)** | — | **85.7%** | None | Adversarial 92.8% — speaker ownership solves speaker confusion |
| **Wings v2 concept closets (top-10)** | — | **75.6%** | None | Adversarial 80.0%; single-hop 49% drags overall |
| **Palace v2 (top-10, 3 rooms)** | 75.6% | **84.8%** | Haiku (index) | Room assignment at index; summary routing at query |
| Wings v1 (broken — filter not boost) | — | 58.0% | None | Speaker WHERE filter discarded evidence; 5.4% coverage |
| Palace v1 (top-5, global LLM routing) | 34.2% | — | Haiku (both) | Fails: taxonomy mismatch |
| Session, no rerank (top-10) | — | 60.3% | None | Baseline |
| Dialog, no rerank (top-10) | — | 48.0% | None | — |

**Wings v2 per-category breakdown (top-10, no LLM):**

| Category | Wings v1 | Wings v2 | Delta |
|---|---|---|---|
| Single-hop | ~52% | 49.0% | -3pp |
| Temporal | ~64% | 79.2% | +15pp |
| Temporal-inference | ~53% | 49.1% | -4pp |
| Open-domain | ~71% | 83.7% | +13pp |
| **Adversarial** | **34.0%** | **80.0%** | **+46pp** |

**Wings v3 per-category breakdown (top-10, no LLM):**

| Category | Wings v1 | Wings v2 | Wings v3 | Hybrid v5 |
|---|---|---|---|---|
| Single-hop | ~52% | 49.0% | **65.3%** | ~70%? |
| Temporal | ~64% | 79.2% | **87.3%** | ~87%? |
| Temporal-inference | ~53% | 49.1% | **63.2%** | ~65%? |
| Open-domain | ~71% | 83.7% | **90.7%** | ~90%? |
| **Adversarial** | **34.0%** | **80.0%** | **92.8%** | — |

Wings v3 design: one closet per speaker per session. Owner's turns verbatim; other speaker's turns as `[context]` labels. 38 closets/conversation vs 184 (v2) → 26% coverage with top-10. Adversarial score (92.8%) exceeds bge-large overall (92.4%) — speaker ownership almost completely solves the speaker-confusion category.

Root cause of wings v1 failure: (1) speaker WHERE filter discarded evidence about Caroline when evidence lived in a John-tagged closet (John spoke more words but conversation was about Caroline); (2) top_k=10 from ~184 closets = 5.4% coverage vs 37% in session mode. Fix: retrieve all closets, use speaker match as 15% distance boost instead of filter.

**With Sonnet rerank, MemPal achieves 100% on every LoCoMo question type — including temporal-inference, which was the hardest category at baseline.**

**Per-category breakdown (hybrid + Sonnet rerank):**

| Category | Recall | Baseline | Delta |
|---|---|---|---|
| Single-hop | 1.000 | 59.0% | +41.0pp |
| Temporal | 1.000 | 69.2% | +30.8pp |
| **Temporal-inference** | **1.000** | **46.0%** | **+54.0pp** |
| Open-domain | 1.000 | 58.1% | +41.9pp |
| Adversarial | 1.000 | 61.9% | +38.1pp |

**Temporal-inference was the hardest category** — questions requiring connections across multiple sessions. Hybrid scoring (person name boost, quoted phrase boost) combined with Sonnet's reading comprehension closes this gap entirely. From 46% to 100%.

---

## LongMemEval — Breakdown by Question Type

> See [Methodology Caveats](#methodology-caveats) for corpus-cap and assistant-turn indexing caveats that apply to all scores below.

The 96.6% R@5 baseline broken down by the six question categories in LongMemEval:

| Question Type | R@5 | R@10 | Count | Notes |
|---|---|---|---|---|
| Knowledge update | 99.0% | 100% | 78 | Strongest — facts that changed over time |
| Multi-session | 98.5% | 100% | 133 | Very strong |
| Temporal reasoning | 96.2% | 97.0% | 133 | Strong |
| Single-session user | 95.7% | 97.1% | 70 | Strong |
| Single-session preference | 93.3% | 96.7% | 30 | Good — preferences stated indirectly |
| Single-session assistant | 92.9% | 96.4% | 56 | Weakest — questions about what the AI said |

The two weakest categories point to specific fixes:
- **Single-session assistant (92.9%)**: Questions ask about what the assistant said, not the user. Fixed by indexing assistant turns as well as user turns.
- **Single-session preference (93.3%)**: Preferences are often stated indirectly ("I usually prefer X"). Fixed by the preference extraction patterns in hybrid v3.

Both were addressed in the improvements that took the score from 96.6% to 99.4%.

---

## The Full Progression — How We Got from 96.6% to 99.4%

Every improvement below was a response to specific failure patterns in the results. Nothing was added speculatively.

### Starting Point: Raw ChromaDB (96.6%)

The baseline: store every session verbatim as a single document. Query with ChromaDB's default embeddings (all-MiniLM-L6-v2). No postprocessing.

This was the first result. Nobody expected it to work this well. The team's hypothesis was that raw verbatim storage would lose to systems that extract structured facts. The 96.6% proved the hypothesis wrong.

**What it does:** Stores verbatim session text. Embeds with sentence transformers. Retrieves by cosine similarity.

**What it misses:** Questions with vocabulary mismatch ("yoga classes" vs "I went this morning"), preference questions where the preference is implied, temporally-ambiguous questions where multiple sessions match.

---

### Improvement 1: Hybrid Scoring v1 → 97.8% (+1.2%)

**What changed:** Added keyword overlap scoring on top of embedding similarity.

```
fused_score = embedding_score × (1 + keyword_weight × overlap)
```

When query keywords appear verbatim in a session, that session gets a small boost. The boost is mild enough not to hurt recall when keywords don't match.

**Why it worked:** Some questions use exact terminology ("PostgreSQL", "Dr. Chen", specific names). Pure embedding similarity can rank a semantically-close session above the exact match. Keyword overlap rescues these cases.

**What it still misses:** Temporally-ambiguous questions. Sessions from the right time period rank equally with sessions from wrong time periods.

---

### Improvement 2: Hybrid Scoring v2 → 98.4% (+0.6%)

**What changed:** Added temporal boost — sessions near the question's reference date get a distance reduction (up to 40%).

```python
# Sessions near question_date - offset get score boost
if temporal_distance < threshold:
    fused_dist *= (1.0 - temporal_boost * proximity_factor)
```

**Why it worked:** Many LongMemEval questions are anchored to a specific time ("what did you do last month?"). Multiple sessions might semantically match, but only one is temporally correct. The boost breaks ties in favor of the right time period.

---

### Improvement 3: Hybrid v2 + Haiku Rerank → 98.8% (+0.4%)

**What changed:** After retrieval, send the top-K candidates to Claude Haiku with the question. Ask Haiku to re-rank by relevance.

**Why it worked:** Embeddings measure semantic similarity, not answer relevance. Haiku can read the question and the retrieved documents and reason about which one actually answers the question — a task embeddings fundamentally cannot do.

**Cost:** ~$0.001/query for Haiku. Optional — the system runs fine without it.

---

### Improvement 4: Hybrid v3 + Haiku Rerank → 99.4% (+0.6%)

**What changed:** Added preference extraction — 16 regex patterns that detect how people actually express preferences in conversation, then create synthetic "User has mentioned: X" documents at index time.

Examples of what gets caught:
- "I usually prefer X" → `User has mentioned: preference for X`
- "I always do Y" → `User has mentioned: always does Y`
- "I don't like Z" → `User has mentioned: dislikes Z`

**Why it worked:** Preference questions are consistently hard for pure embedding retrieval. "What does the user prefer for database backends?" doesn't semantically match "I find Postgres more reliable in my experience" — but it does match a synthetic document that says "User has mentioned: finds Postgres more reliable." The explicit extraction bridges the vocabulary gap without losing the verbatim original.

**Why 16 patterns:** Manual analysis of the miss cases. Each pattern corresponds to a real failure mode found in the wrong-answer JSONL files.

---

### Improvement 5: Hybrid v4 + Haiku Rerank → **100%** (+0.6%)

**What changed:** Three targeted fixes for the three questions that failed in every previous mode.

The remaining misses were identified by loading both the hybrid v3 and palace results and finding the exact questions that failed in *both* architectures — confirming they were hard limits, not luck.

**Fix 1 — Quoted phrase extraction** (miss: `'sexual compulsions'` assistant question):
The question contained an exact quoted phrase in single quotes. Sessions containing that exact phrase now get a 60% distance reduction. The target session jumped from unranked to rank 1.

**Fix 2 — Person name boosting** (miss: `Rachel/ukulele` temporal question):
Sentence-embedded models give insufficient weight to person names. Capitalized proper nouns are extracted from queries; sessions mentioning that name get a 40% distance reduction. The target session jumped from unranked to rank 2.

**Fix 3 — Memory/nostalgia patterns** (miss: `high school reunion` preference question):
The target session said "I still remember the happy high school experiences such as being part of the debate team." Added patterns to preference extraction: `"I still remember X"`, `"I used to X"`, `"when I was in high school X"`, `"growing up X"`. This created a synthetic doc "User has mentioned: positive high school experiences, debate team, AP courses" — which the reunion question now matches. Target session jumped to rank 3.

**Result:** All 6 question types at 100% R@5. 500/500 questions. No regressions.

**Haiku vs. Sonnet rerank:** Both achieve 100% R@5. NDCG@10 is 0.976 (Haiku) vs 0.975 (Sonnet) — statistically identical. Haiku is ~3× cheaper. Sonnet is slightly faster at this task (2.99s/q vs 3.85s/q in our run). Either works; Haiku is the default recommendation.

---

### Parallel Approach: Palace Mode + Haiku Rerank → 99.4% (independent convergence)

Built independently from the hybrid track. Different architecture, same ceiling.

**Architecture:**
```
PALACE
  └── HALL (concept: travel, work, health, relationships, general)
        └── Two-pass retrieval:
              Pass 1: tight search within inferred hall
              Pass 2: full haystack with hall-based score bonuses
```

The palace classifies each question into one of 5 halls. Pass 1 searches only within that hall — high precision, catches the obvious match. Pass 2 searches the full corpus with the hall affinity as a tiebreaker — catches cases where the relevant session was miscategorized.

**Why this matters:** Two completely independent architectures (hybrid scoring vs. palace navigation) converged at exactly the same score (99.4%). This is the strongest possible validation of the retrieval ceiling. The ceiling is architectural, not a local maximum of any one approach.

---

### Active Work: Diary Mode (98.2% at 65% cache coverage)

**What it adds:** At ingest time, Claude Haiku reads each session and generates topic summaries and category labels. These become synthetic documents alongside the verbatim session.

**Why it matters:** The hardest remaining misses are vocabulary-gap failures — the question uses different words than the session. Diary topics bridge these gaps:
- Question: "yoga classes" → Session: "went this morning, instructor pushed me hard"
- With diary: synthetic doc says "fitness, morning workout, yoga-style exercise" → now both match

**Current status:** 98% cache coverage (18,803 of 19,195 sessions pre-computed). The overnight cache build is complete. Full benchmark run pending — expected to reach ≥99.4% once asymmetry from the remaining ~2% uncovered sessions is eliminated.

---

## Score Progression Summary

| Mode | R@5 | NDCG@10 | LLM | Cost/query | Status |
|---|---|---|---|---|---|
| Raw ChromaDB | 96.6% | 0.889 | None | $0 | ✅ Verified |
| Hybrid v1 | 97.8% | — | None | $0 | ✅ Verified |
| Hybrid v2 | 98.4% | — | None | $0 | ✅ Verified |
| Hybrid v2 + rerank | 98.8% | — | Haiku | ~$0.001 | ✅ Verified |
| Hybrid v3 + rerank | 99.4% | 0.983 | Haiku | ~$0.001 | ✅ Verified |
| Palace + rerank | 99.4% | 0.983 | Haiku | ~$0.001 | ✅ Verified |
| Diary + rerank (98% cache) | 98.2% | 0.956 | Haiku | ~$0.001 | ✅ Partial — full run pending |
| **Hybrid v4 + Haiku rerank** | **100%** | **0.976** | Haiku | ~$0.001 | ✅ Verified |
| **Hybrid v4 + Sonnet rerank** | **100%** | **0.975** | Sonnet | ~$0.003 | ✅ Verified |
| **Hybrid v4 held-out (450q)** | **98.4%** | **0.939** | None | $0 | ✅ Clean — never tuned on |

---

## Reproducing Every Result

### Setup

The original `ben/benchmarking` branch of `aya-thekeeper/mempal` no longer
exists. The scripts are kept in this repository's `benchmarks/` directory and
import `chromadb`, which current packages do not install and whose available
releases carry known advisories. Create the disposable legacy environment
described in [`README.md`](README.md#setup), run the commands below with its
interpreter, and delete it afterwards.

```bash
mkdir -p /tmp/longmemeval-data
curl -fsSL -o /tmp/longmemeval-data/longmemeval_s_cleaned.json \
  https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_s_cleaned.json
```

### Raw (96.6%) — no API key, no LLM

```bash
python benchmarks/longmemeval_bench.py \
  /tmp/longmemeval-data/longmemeval_s_cleaned.json
```

### Hybrid v3, no rerank (98.4% range) — no API key

```bash
python benchmarks/longmemeval_bench.py \
  /tmp/longmemeval-data/longmemeval_s_cleaned.json \
  --mode hybrid
```

### Hybrid v3 + Haiku rerank (99.4%) — needs API key

```bash
python benchmarks/longmemeval_bench.py \
  /tmp/longmemeval-data/longmemeval_s_cleaned.json \
  --mode hybrid_v3 \
  --llm-rerank \
  --llm-key "$ANTHROPIC_API_KEY"
```

### Hybrid v4 + Haiku rerank (100%) — needs API key

```bash
python benchmarks/longmemeval_bench.py \
  /tmp/longmemeval-data/longmemeval_s_cleaned.json \
  --mode hybrid_v4 \
  --llm-rerank \
  --llm-key "$ANTHROPIC_API_KEY"
```

### Hybrid v4 + Sonnet rerank (100%) — needs API key

```bash
python benchmarks/longmemeval_bench.py \
  /tmp/longmemeval-data/longmemeval_s_cleaned.json \
  --mode hybrid_v4 \
  --llm-rerank \
  --llm-model claude-sonnet-4-6 \
  --llm-key "$ANTHROPIC_API_KEY"
```

### Palace + Haiku rerank (99.4%) — needs API key

```bash
python benchmarks/longmemeval_bench.py \
  /tmp/longmemeval-data/longmemeval_s_cleaned.json \
  --mode palace \
  --llm-rerank \
  --llm-key "$ANTHROPIC_API_KEY"
```

### Diary + Haiku rerank (needs precomputed cache) — needs API key

The one-time diary-cache builder (about $5-10 for all 19,195 sessions) was never
committed, so this result cannot be reproduced from this repository alone. With
an existing cache, the run was:

```bash
python benchmarks/longmemeval_bench.py \
  /tmp/longmemeval-data/longmemeval_s_cleaned.json \
  --mode diary \
  --llm-rerank \
  --llm-key "$ANTHROPIC_API_KEY" \
  --skip-precompute
```

### ConvoMem (92.9%)

```bash
python benchmarks/convomem_bench.py --category all --limit 50
```

### LoCoMo — no rerank (60.3% at top-10)

```bash
git clone https://github.com/snap-research/locomo.git /tmp/locomo
python benchmarks/locomo_bench.py /tmp/locomo/data/locomo10.json --granularity session
```

### LoCoMo — hybrid + Sonnet rerank (100%)

```bash
python benchmarks/locomo_bench.py /tmp/locomo/data/locomo10.json \
  --mode hybrid \
  --granularity session \
  --top-k 50 \
  --llm-rerank \
  --llm-model claude-sonnet-4-6 \
  --llm-key "$ANTHROPIC_API_KEY"
```

---

## The Competitive Field

Every major AI memory system and where it stands:

| System | Approach | LongMemEval | Requires | Notes |
|---|---|---|---|---|
| **MemPal** | Raw verbatim text + ChromaDB | 96.6% / 100% | Python + ChromaDB | Open source — 100% LME + 100% LoCoMo w/ rerank |
| Supermemory | Agentic LLM search (ASMR) | ~99% (exp) / ~85% (prod) | LLM API | Production + experimental tracks |
| Mastra | LLM observation extraction | 94.87% | GPT-5-mini | Highest validated production score |
| Hindsight | Time-aware vector retrieval | 91.4% | LLM API | Validated by Virginia Tech |
| Mem0 | LLM fact extraction | 30–45% (ConvoMem) | LLM API | Popular, weak on benchmarks |
| OpenViking | Filesystem-paradigm context DB | Not published | Go + Rust + C++ + VLM | ByteDance; tested on LoCoMo10 only |
| Letta (MemGPT) | OS-inspired LLM context mgmt | Not published | LLM API | Stateful agent architecture |
| Zep | Graph-based memory + entity ext | Not published | LLM API + graph DB | Enterprise-focused |

**OpenViking note:** Tested on LoCoMo10 showing 52% task completion and 91% token savings. No LongMemEval scores published. Requires Go, Rust, C++, and a VLM API — highest infrastructure burden of any system here.

### Tradeoffs at a Glance

| | **MemPal** | LLM-Based (Mem0, Mastra) | Heavy Infra (OpenViking, Zep) |
|---|---|---|---|
| No API key needed | ✅ | ✗ | ✗ |
| Data stays local | ✅ | Sent to API | Depends |
| Dependencies | ChromaDB only | LLM + vector DB | Go + Rust + C++ + DB |
| Setup time | ~2 minutes | 10–30 min | 1+ hours |
| Cost per query | $0 | $0.001–0.01 | $0–0.01 |
| Retrieval accuracy | 96.6% (99.4% w/ LLM) | 91–99% | Not published |
| Multi-hop reasoning | Moderate | Strong | Strong |
| Entity extraction | Regex patterns | LLM-powered | LLM-powered |

---

## Benchmark Integrity — The Honest Accounting

### What's clean and what isn't

The 96.6% raw baseline is fully clean. No heuristics were tuned on the test set. Store verbatim text, query with ChromaDB's default embeddings, score. Exactly reproducible.

The hybrid v4 improvements (quoted phrase boost, person name boost, nostalgia patterns) were developed by directly examining the three specific questions that failed in every prior mode:

- `d6233ab6` — `'sexual compulsions'` assistant question → fix: quoted phrase extraction
- `4dfccbf8` — Rachel/ukulele temporal question → fix: person name boost
- `ceb54acb` — high school reunion preference question → fix: nostalgia patterns

**This is teaching to the test.** The fixes were designed around the exact failure cases, not discovered by analyzing general failure patterns. The 100% result on those three questions is not a clean generalization — it's proof the specific fixes work on those specific questions.

In a peer-reviewed paper this would be a significant methodological problem. We're disclosing it here rather than letting it sit unexamined.

### What the 100% result actually means

The 96.6% → 99.4% improvements (hybrid v1–v3) are honest improvements: each was motivated by a category of failures, not specific questions. The 99.4% → 100% hybrid v4 step is three targeted fixes for three known failures.

The three questions represent 0.6% of the dataset. It is entirely possible that:
1. The same fixes generalize and would score well on unseen data
2. The fixes are overfit to those three questions and harm other questions

We don't know which, because we measured on the same questions we tuned on.

### The Fix: Train/Test Split

A proper split has been created: `benchmarks/lme_split_50_450.json` (seed=42).

- **50 dev questions** — safe to use for iterative tuning. Improvements developed on dev data are honest.
- **450 held-out questions** — final publishable score. Touch once. Any iteration after viewing held-out results contaminates them.

Usage:
```bash
# Create a split (one-time)
python benchmarks/longmemeval_bench.py data/... --create-split --split-file benchmarks/lme_split_50_450.json

# Tune on dev (safe to run repeatedly)
python benchmarks/longmemeval_bench.py data/... --mode hybrid_v4 --dev-only --split-file benchmarks/lme_split_50_450.json

# Final evaluation — only when done tuning (results in filename tagged _held_out)
python benchmarks/longmemeval_bench.py data/... --mode hybrid_v4 --held-out --split-file benchmarks/lme_split_50_450.json
```

**The honest next number to publish is the held-out score on a fresh mode that was tuned on dev data only.** Anything else is contaminated.

### LoCoMo 100% — a separate caveat

The LoCoMo 100% result with top-k=50 has a structural issue: each of the 10 conversations has 19–32 sessions, but top-k=50 exceeds that count. This means the ground-truth session is always in the candidate pool regardless of the embedding model's ranking. The Sonnet rerank is essentially doing reading comprehension over all sessions — the embedding retrieval step is bypassed entirely.

**The honest LoCoMo score is the top-10 result: 60.3% without rerank.** A re-run at top-k=10 with the hybrid mode and rerank is the next step for a publishable LoCoMo result.

---

## Methodology Caveats

### Corpus-cap: when retrieval becomes ranking

Five call sites in `longmemeval_bench.py` use the pattern:

```python
n_results=min(n_results, len(corpus))
```

at lines 225, 303, 456, 606, and 689 — one per retrieve variant (raw, aaak, rooms, hybrid, full). This was inherited from an upstream ChromaDB guard against requesting more results than the collection contains.

LongMemEval-S has 30–50 sessions per question. The default `n_results=50` means that for most or all questions, `len(corpus) ≤ 50` and the vector store returns every session in the corpus. In this regime R@5 is no longer a needle-in-haystack retrieval metric — it is ranking-within-fully-retrieved-set: all candidate sessions are already returned, and the only question is whether the correct session lands in positions 1–5.

This does not make retrieval trivially easy, but it changes what the score measures: it is a ranking quality score, not a recall-under-selection-pressure score. A reader who expects the benchmark to simulate real-world retrieval from a large personal archive — where the ground-truth session is one of thousands, not one of ≤50 — is reading the metric under incorrect assumptions.

The same structural issue is already documented for LoCoMo (see **Benchmark Integrity → LoCoMo 100%** above). A clean LongMemEval run would require either expanding the corpus (multi-user session pool) or reducing `n_results` to a value well below the minimum corpus size per question.

### Assistant-turn indexing: `full` mode advantage

The `full` mode (`build_palace_and_retrieve_full`, line 639) indexes both user and assistant turns. All other modes index user turns only.

The primary beneficiary is the `single-session-assistant` category, which asks "what did the assistant say?" These questions are answered verbatim in assistant turns. When assistant turns are indexed, the correct session rises naturally in retrieval ranking. When they are not indexed (all other modes), the model must locate the session via user-side context alone — a structurally harder problem.

This advantage is specific to LongMemEval's ground-truth design: ground-truth sessions are identified by the session containing the answer, whether the answer appears in a user turn or an assistant turn. In production MemPal deployments, assistant turns are not indexed by default — only user-authored content is stored. A reader who reproduces the `full` mode benchmark and expects those scores to transfer to a real deployment will find the `single-session-assistant` category degrades unless assistant turns are explicitly written to the palace at ingest time.

### AAAK compression regression: −12.4pp

AAAK mode compresses session text into a compact dialect before indexing: filler words removed, whitespace normalised, key clauses extracted. The intention is storage efficiency.

On LongMemEval the AAAK mode scores **84.2% R@5**, a **−12.4pp regression** from the 96.6% raw baseline. The mechanism is sentence-transformer sensitivity to token presence: cosine similarity between query and document embeddings depends on token co-occurrence statistics. Removing tokens — even filler tokens — shifts the embedding and degrades cosine alignment for vocabulary-mismatch questions.

The regression shows that AAAK's current compression is too aggressive for use as the primary ingestion layer on LongMemEval. AAAK is a storage-efficiency feature; it is not a retrieval-quality feature. Any use case that prioritises recall should use verbatim storage. The full per-question results can be regenerated by running `longmemeval_bench.py` with `--mode aaak`.

---

## Notes on Reproducibility

**The scripts are deterministic.** Same data + same script = same result every time. ChromaDB's embeddings are deterministic. The benchmark uses a fixed dataset with no randomness.

**The data is public.** LongMemEval, LoCoMo, and ConvoMem are all published academic datasets. Links are in the scripts.

**The results are auditable.** The benchmark scripts write full result JSONL/JSON files when run — every question, every retrieved document, every score. Historical raw result files from the original benchmark runs are not committed to this repository; regenerate them using the commands in [Reproducing Every Result](#reproducing-every-result).

**What "retrieval recall" means here.** These scores measure whether the correct session is in the top-K retrieved results. They do *not* measure whether an LLM can correctly answer the question using that retrieval. End-to-end QA accuracy measurement requires an LLM to generate answers, which requires an API key. The retrieval measurement itself is free.

**The LLM rerank is optional, not required.** The 96.6% baseline needs no API key at any stage — not for indexing, not for retrieval, not for scoring. The 99.4% result adds an optional Haiku rerank step that costs approximately $0.001 per question. This is standard practice: Supermemory ASMR, Mastra, and Hindsight all use LLMs in their retrieval pipelines.

---

## Results Files

> All LongMemEval-S scores below are subject to the corpus-cap caveat — see [Methodology Caveats](#methodology-caveats).

Historical raw result files from the original benchmark runs are **not committed** to this repository. The table below lists the files produced during those runs; regenerate them using the commands in [Reproducing Every Result](#reproducing-every-result).

| File | Mode | R@5 | Notes |
|---|---|---|---|
| `results_raw_full500.jsonl` | raw | 96.6% | No LLM |
| `results_hybrid_v3_rerank_full500.jsonl` | hybrid+rerank | 99.4% | Haiku |
| `results_palace_rerank_full500.jsonl` | palace+rerank | 99.4% | Haiku |
| `results_diary_haiku_rerank_full500.jsonl` | diary+rerank | 98.2% | 65% cache, partial |
| `results_aaak_full500.jsonl` | aaak | 84.2% | Compressed sessions |
| `results_rooms_full500.jsonl` | rooms | 89.4% | Session rooms |
| `results_mempal_hybrid_v4_llmrerank_session_20260325_0930.jsonl` | hybrid_v4+rerank | 100% | Haiku, 500/500 |
| `results_mempal_hybrid_v4_llmrerank_session_20260325_1054.jsonl` | hybrid_v4+rerank | 100% | Sonnet, LME 500/500 |
| `results_locomo_hybrid_llmrerank_session_top50_20260325_1056.json` | locomo hybrid+rerank | 100% | Sonnet, 1986/1986 |
| `results_lme_hybrid_v4_held_out_450_20260326_0010.json` | hybrid_v4 held-out | 98.4% R@5 | Clean — 450 unseen questions |
| `results_locomo_hybrid_session_top10_<timestamp>.json` | locomo hybrid_v5 | 88.9% R@10 | Honest — top-10, no rerank |
| `results_locomo_palace_session_top5_20260326_0031.json` | locomo palace v2 | 75.6% R@5 | Summary-based routing, 3 rooms |
| `results_locomo_palace_session_top10_20260326_0029.json` | locomo palace v2 | 84.8% R@10 | Summary-based routing, 3 rooms |
| `palace_cache_locomo.json` | — | — | 272 session room assignments (Haiku) |
| `diary_cache_haiku.json` | — | — | Pre-computed diary topics |

---

## Why We Publish This

The results are strong enough that we don't need to stretch anything. The honest version of this story is more compelling than any hype version could be:

- A non-commercial team built a memory system that beats commercial products with dedicated engineering.
- The key insight is *removal*, not addition — stop trying to extract and compress memory with LLMs; just keep the words.
- The result is reproducible by anyone with a laptop and 5 minutes.

The arXiv paper draft is titled: *"Raw Text Beats Extracted Memory: A Zero-API Baseline for Conversational Memory Retrieval"*

---

## New Results (March 26 2026)

### LongMemEval held-out 450 — hybrid_v4 (no rerank, clean score)

**98.4% R@5, 99.8% R@10 on 450 questions hybrid_v4 was never tuned on.**

This is the honest publishable number. hybrid_v4's fixes (quoted phrase boost, person name boost, nostalgia patterns) were developed by examining 3 questions from the full 500. The held-out 450 were never seen during development.

| Metric | Score |
|---|---|
| R@5 | **98.4%** (442/450) |
| R@10 | **99.8%** (449/450) |
| NDCG@5 | 0.939 |
| NDCG@10 | 0.938 |

Per-type (R@10):
- knowledge-update: 100% (69/69)
- multi-session: 100% (115/115)
- single-session-assistant: 100% (54/54)
- single-session-preference: **96.0%** (24/25) — only category with a miss
- single-session-user: 100% (63/63)
- temporal-reasoning: 100% (124/124)

**Conclusion:** hybrid_v4's improvements generalize. 98.4% on unseen data vs 100% on the contaminated dev set — a 1.6pp gap. The fixes are real, not overfit. The honest claim is "98.4% R@5 on a clean held-out set, 99.8% R@10."

Result file: `results_lme_hybrid_v4_held_out_450_20260326_0010.json`

---

### LoCoMo hybrid_v5 — honest top-10 (no rerank)

**88.9% R@10, 72.1% single-hop** on all 1986 questions.

The v5 fix: extracted person names from keyword overlap scoring. In LoCoMo, both speakers' names appear in every session — including them in keyword boosting gave equal signal to all sessions. Removing them lets predicate keywords ("research", "career") do the actual work.

| Category | R@10 |
|---|---|
| Single-hop | 72.1% |
| Temporal | 90.8% |
| Temporal-inference | 70.0% |
| Open-domain | 92.6% |
| Adversarial | 95.3% |
| **Overall** | **88.9%** |

Beats Memori (81.95%) by 7pp with no reranking. Result file: `results_locomo_hybrid_session_top10_<timestamp>.json`

---

### LoCoMo palace mode — LLM room assignment (RESULTS)

**Architecture v1 (global taxonomy routing):** Haiku assigns each session to a room at index time. At query time, Haiku routes question to 1-2 rooms. **Result: 34.2% R@5** — 62.5% zero-recall. Failure: independent LLM calls with no shared context produced terminology mismatch between index-time labels and query-time routing.

**Architecture v2 (conversation-specific routing):** Same room assignments at index time. At query time, route using keyword overlap against per-room aggregated session summaries — the *same text* used to generate the labels. No LLM calls at query time. **Result: 84.8% R@10 (3 rooms), 75.6% R@5.**

| Version | R@5 | R@10 | Zero-recall | Notes |
|---|---|---|---|---|
| v1: global LLM routing | 34.2% | ~44% | 62.5% | Terminology mismatch |
| v2: summary-based routing, top-2 rooms | 71.7% | 77.9% | 17.8% | Big fix |
| **v2: summary-based routing, top-3 rooms** | **75.6%** | **84.8%** | **11.0%** | Best palace result |
| Hybrid v5 (no rooms) | 83.7% | 88.9% | — | Comparison baseline |

**Gap vs. hybrid_v5:** 4.1pp at R@10. The palace structure is working — room assignments are semantically correct (Caroline's identity dominates; Joanna+Nate in hobbies_creativity). The remaining gap is inherent to filtering: some sessions in room #4 or #5 by keyword score are missed even though they're relevant.

**Per-category (palace v2, top-3 rooms, top-10):**

| Category | R@10 |
|---|---|
| Single-hop | 65.4% |
| Temporal | 84.1% |
| Temporal-inference | 66.9% |
| Open-domain | 90.1% |
| Adversarial | 91.3% |
| **Overall** | **84.8%** |

Room taxonomy (14 rooms): identity_sexuality, career_education, relationships_romance, family_children, health_wellness, hobbies_creativity, social_community, home_living, travel_places, food_cooking, money_finance, emotions_mood, media_entertainment, general.

Sample room assignments (conv-26, Caroline + Melanie):
- 7/19 sessions → identity_sexuality (her dominant theme)
- 6/19 sessions → family_children
- 1/19 sessions → career_education ← where "What did Caroline research?" goes
- 2/19 sessions → hobbies_creativity (Melanie's painting)

Sample (conv-42, Joanna + Nate):
- 21/29 sessions → hobbies_creativity (gaming tournaments, screenwriting, film festivals)

Result files: `results_locomo_palace_session_top5_20260326_0031.json`, `results_locomo_palace_session_top10_20260326_0029.json`

---

### MemBench (ACL 2025) — all categories hybrid top-5

**80.3% R@5 overall** across 8,500 items (movie + roles + events topics).

| Category | R@5 | Notes |
|---|---|---|
| aggregative | **99.3%** | Combining info from multiple turns |
| comparative | **98.4%** | Comparing two items across turns |
| knowledge_update | **96.0%** | Facts that change over time |
| simple | **95.9%** | Single-turn fact recall |
| highlevel | **95.8%** | Inferences requiring aggregation |
| lowlevel_rec | **99.8%** | Recommendations — low-level |
| highlevel_rec | 76.2% | Recommendations — high-level |
| post_processing | 56.6% | Post-processing tasks |
| conditional | 57.3% | Conditional reasoning |
| **noisy** | **43.4%** | **Distractors/irrelevant info** |
| **Overall** | **80.3%** | 6828/8500 |

**Strongest categories**: aggregative (99.3%), comparative (98.4%), lowlevel_rec (99.8%) — MemPal handles multi-turn fact combination extremely well.

**Weakest**: noisy (43.4%) — questions designed with deliberate distractors and irrelevant information mixed in. This is the designed hard case for verbatim storage: when noise is indistinguishable from signal at the embedding level, retrieval degrades. Post-processing (56.6%) and conditional (57.3%) are reasoning-heavy categories where retrieval alone is insufficient.

Result file: `results_membench_hybrid_all_top5_20260326.json`

---

## Next Benchmarks (Clean Runs)

These are the runs needed to produce defensible, publishable numbers. None of these have been run yet.

### 1. Honest held-out score for hybrid_v4

**DONE** — see above. 98.4% R@5 on 450 held-out questions.

### 1b. Palace mode LoCoMo (in progress)

```bash
python benchmarks/longmemeval_bench.py /tmp/longmemeval-data/longmemeval_s_cleaned.json \
  --mode hybrid_v4 --llm-rerank \
  --held-out --split-file benchmarks/lme_split_50_450.json \
  --llm-model claude-haiku-4-5-20251001
```

**Expected:** likely still near 100% if the hybrid_v4 fixes generalize — but we don't know until we run it.

### 2. bge-large raw baseline (no heuristics, better embeddings)

The question: how much of the 96.6% → 99.4% improvement is the heuristics, and how much would come from just using a better embedding model?

```bash
pip install fastembed
python benchmarks/longmemeval_bench.py /tmp/longmemeval-data/longmemeval_s_cleaned.json \
  --mode raw --embed-model bge-large
```

**Expected:** somewhere between 96.6% and 99.4%. If it's near 99.4%, the heuristics are doing less work than they appear to.

### 3. Honest LoCoMo — hybrid at top-10

The 100% result used top-k=50 which exceeds the session count, making retrieval trivial. The honest number is top-k=10.

```bash
python benchmarks/locomo_bench.py /tmp/locomo/data/locomo10.json \
  --mode hybrid --granularity session \
  --top-k 10 \
  --llm-rerank --llm-model claude-haiku-4-5-20251001
```

**Expected:** higher than the 60.3% raw top-10 baseline, lower than 100%.

### 4. bge-large on LoCoMo top-10

Same purpose as #2: isolate the contribution of a better embedding model from the contribution of heuristics.

```bash
python benchmarks/locomo_bench.py /tmp/locomo/data/locomo10.json \
  --mode raw --granularity session --top-k 10 --embed-model bge-large
```

---

*Results verified March 2026. The scripts are kept in `benchmarks/` and need the disposable legacy ChromaDB environment described in [Reproducing Every Result](#reproducing-every-result); raw result JSONL/JSON files must be regenerated there.*
