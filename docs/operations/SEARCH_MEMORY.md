# Search-only stdio memory, 2026-12-09

Phase 1 was an unshipped Linux allocator experiment. It is **rejected and
reverted**: `malloc_trim` does nothing on the intended macOS deployment and the
Linux repeats were slower. The historical measurements and disposable benchmark
harnesses below are retained for comparison, not as a recommended optimization.
No release or installed deployment was changed.

## Method and evidence

Linux x86_64, Python 3.12.3, 24 logical CPUs, no memory pressure. Dependencies:
FastEmbed 0.9.1, ONNX Runtime 1.32.0, LanceDB 0.42.1, PyArrow 24.0.0,
NumPy 2.5.5 and MCP 2.3.0. The baseline is
`ac3754eb896941325b6cd33afc7fc59dc397196e`. No dependency or version was changed
between wheels.

The installed CLI mined copies of README.md, OFFLINE_USAGE.md, HOW_SEARCH_WORKS.md
and BACKUP_RESTORE.md into a disposable palace: 4 files, 110 drawers. Both wheels
searched that same palace. All runtime searches used `HF_HUB_OFFLINE=1` and
`TRANSFORMERS_OFFLINE=1`, after explicit model fetching into an isolated cache.
No AI client, credential or real user palace was used.

`benchmarks/remote_memory_bench.py` launches the actual installed
`mempalace-code-mcp --tools=search`, with cwd outside the checkout. It sends
initialize, initialized notification, tools/list, then 20 fixed queries. tools/list
must expose exactly `mempalace_search`. For each concurrency group it keeps every
process alive, issues each query concurrently, and records memory at protocol
completion boundaries. Idle processes have neither ONNX Runtime nor tokenizers
native libraries mapped. The separate missing-cache smoke also proves that idle
startup does not require model files.

RSS and per-process high-water RSS come from `/proc/PID/status`; PSS comes from
`smaps_rollup`. “Steady” means immediately after a completed response, with no
artificial delay, while stdin stays open. Peak figures for groups are **sums of
individual high-water marks**, not a sampled simultaneous group peak. RSS counts
shared library pages in every process; PSS divides shared pages among processes.
One run per case is a sizing observation, not a statistical performance claim.

The public-safe [measurement receipt](../task-evidence/remote-memory-rss-2026-12-09.json)
retains per-process measurements, queries, latencies, dependency and wheel
identities, fixture digests and comparison results. Full temporary search
payloads and embeddings were compared before their disposal; hashes retain the
comparison identity without retaining local fixture paths.

## Measurements

The tables below are finalized from the measurement receipt. All memory is MiB
(1,048,576 bytes), not decimal MB. The first baseline run briefly overlapped an
attribution probe; an isolated baseline repeat supplies the final comparison.

| Sessions | Wheel | Idle RSS | First RSS / peak | After 20 RSS / peak |
|---:|---|---:|---:|---:|
| 1 | Before | 31.9 | 293.0 / 367.1 | 303.4 / 397.7 |
| 1 | After | 32.1 | 239.1 / 367.1 | 244.1 / 378.7 |
| 4 | Before | 97.0 | 1210.7 / 1457.2 | 1212.1 / 1577.9 |
| 4 | After | 97.1 | 955.1 / 1467.4 | 976.7 / 1513.6 |
| 8 | Before | 194.0 | 2385.8 / 2933.7 | 2405.0 / 3156.6 |
| 8 | After | 194.4 | 1910.5 / 2933.4 | 1949.4 / 3022.4 |

After 20 searches, aggregate PSS is **290.7 → 231.3 MiB** for 1 session,
**793.3 → 557.8 MiB** for 4, and **1443.0 → 987.5 MiB** for 8. Eight-session
steady RSS falls **18.9%** (455.6 MiB); PSS falls **31.6%**. Single-session
growth above idle falls from **271.5 to 212.0 MiB** (21.9%).

| Sessions | First response seconds, before / after | Queries 2–20 median seconds, before / after |
|---:|---:|---:|
| 1 | 1.794 / 1.823 | 0.323 / 0.415 |
| 4 | 2.174–2.420 / 1.963–2.609 | 0.891 / 1.132 |
| 8 | 2.616–3.469 / 2.336–3.778 | 1.700 / 1.955 |

The final candidate sample has 15–29% higher median subsequent-query latency.
An earlier candidate sample measured 0.315 / 0.758 / 1.287 seconds for 1/4/8
sessions, so these shared-host samples do not isolate allocator cost from host
load. Treat slower queries as a residual trade-off to validate on deployment,
not as a measured speed improvement. Phase 1 does not cache the model.

## Where memory goes

The receipt's `probe.after` attribution sample runs separately from stdio and retains one model to separate
loading from inference. Its sequential import deltas are order dependent; they
are not disjoint ownership accounting:

| Stage | RSS MiB | Increment MiB |
|---|---:|---:|
| Storage module | 23.0 | — |
| NumPy | 35.0 | 12.0 |
| PyArrow | 60.9 | 25.9 |
| LanceDB import | 128.9 | 68.0 |
| ONNX Runtime import | 146.2 | 17.3 |
| tokenizers import | 149.4 | 3.2 |
| FastEmbed import | 171.4 | 21.9 |
| ONNX session constructed | 307.0 | 134.7 from just before session creation |
| Tokenizer loaded | 308.9 | 1.9 |
| First inference | 318.8 | 9.9 |
| Twentieth inference | 323.0 | 4.2 |

The model file is 90,387,630 bytes (86.2 MiB). The 134.7 MiB session delta includes
weights, graph optimization/prepacking and runtime allocations; RSS alone cannot
separate their exact resident shares. It is incorrect to attribute the whole
search jump to model weights or to the CPU arena. Native dependency imports are
substantial, and retained allocator pages survive model destruction.

After the fixed-input batch, releasing the probe's model and collecting Python
garbage left 243.9 MiB; allocator reclamation reduced it to 190.3 MiB. The probe's
absolute floor is lower than stdio's because it does not perform Lance queries.
The real stdio path creates a temporary store/model on each search; it already
releases them on return, but glibc can retain freed buffers until process exit.
The handler now reclaims those unused pages at that existing ownership boundary.

Controlled single-session stdio ablations:

| Experiment | RSS after 20 queries MiB | Decision |
|---|---:|---|
| First baseline sample | 301.2 | Reference for these ablations |
| ONNX threads=1 | 298.8 | Drop: no material steady RSS reduction |
| CPU memory arena disabled | 303.3 | Drop: no reduction |
| gc.collect only | 311.9 | Drop: no reduction |
| gc.collect plus allocator trim | 243.1 | Drop GC: no additional benefit |
| Allocator trim only, injected experiment | 244.0 | Retain trim; verify in final wheel |

FastEmbed exposes `threads` (both intra/inter-op) and `enable_cpu_mem_arena`.
It does not expose `enable_mem_pattern`; no unsupported argument, private runtime
patch or dependency fork was introduced. Threads=1 reduced retained-model probe
RSS by only about 5 MiB, and the actual stdio model has already been released at
the steady measurement boundary. Allocator trim is the sole runtime change.
There was no new lazy-loading change: startup was already lazy and is now also
covered against FastEmbed/ONNX/tokenizers eager imports.

## Functional checks

- All 260 before/after stdio responses compare exactly, including ordered top-5
  IDs, verbatim content, metadata and similarity scores.
- All 25 fixed inputs (5 committed compatibility texts plus the 20 queries), each
  with 384 dimensions, produce byte-identical embeddings; maximum absolute delta
  is zero. The model and its provenance/cache contract are unchanged; no model
  replacement requiring a new text benchmark was attempted.
- Installed-wheel recovery smoke: initialize/tools/list with no cache; search
  refuses with fetch-model recovery; provision a disposable cache and retry in
  that same stdio process successfully; unknown wing refuses; kill the owned
  child with a request outstanding and restart; obtain the same result. Four
  durable palace files remain byte-identical; real CLI `health --json` exits 0.
  The kill check proves restart with an outstanding request, not a crash at a
  precisely instrumented inference instruction.
- Affected source tests: baseline **539 passed**, candidate **545 passed**. This
  includes prepared-cache real embedding compatibility and large-batch memory
  tests, not just the deterministic ordinary storage fixtures. One existing
  optimize warning remains. Ruff check/format and both Pyright configurations
  pass with zero errors.

Reproduction commands, with `RSS_ROOT` a newly created disposable directory and
`REPO` the candidate checkout. The original baseline was built in place before
the runtime edit. To reproduce from the candidate, archive the recorded base as
below; keep the candidate benchmark scripts available throughout. Keep the same
venv, model and palace for both wheels:

```sh
REPO="$PWD"
RSS_ROOT=$(mktemp -d /tmp/mempalace-rss-XXXXXXXX)
export UV_CACHE_DIR="$RSS_ROOT/uv-cache"
mkdir -p "$RSS_ROOT/base-src"
git archive ac3754eb896941325b6cd33afc7fc59dc397196e | tar -x -C "$RSS_ROOT/base-src"
uv build --wheel "$RSS_ROOT/base-src" --out-dir "$RSS_ROOT/before"
uv venv --python 3.12 "$RSS_ROOT/venv"
uv pip install --python "$RSS_ROOT/venv/bin/python" \
  "$RSS_ROOT/before/mempalace_code-1.16.5-py3-none-any.whl[dev,spellcheck,treesitter]"
mkdir -p "$RSS_ROOT/home" "$RSS_ROOT/fixture"
cp README.md docs/OFFLINE_USAGE.md docs/HOW_SEARCH_WORKS.md \
  docs/BACKUP_RESTORE.md "$RSS_ROOT/fixture/"

rssrun() {
  env -u HF_TOKEN -u HUGGING_FACE_HUB_TOKEN HOME="$RSS_ROOT/home" \
    HF_HOME="$RSS_ROOT/hf" HF_HUB_DISABLE_TELEMETRY=1 \
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$@"
}
rssrun env HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 \
  "$RSS_ROOT/venv/bin/mempalace-code" fetch-model
rssrun "$RSS_ROOT/venv/bin/mempalace-code" --palace "$RSS_ROOT/palace" \
  init "$RSS_ROOT/fixture" --yes --skip-model-download
rssrun "$RSS_ROOT/venv/bin/mempalace-code" --palace "$RSS_ROOT/palace" \
  mine "$RSS_ROOT/fixture" --wing public-docs
rssrun "$RSS_ROOT/venv/bin/python" benchmarks/remote_memory_bench.py \
  --executable "$RSS_ROOT/venv/bin/mempalace-code-mcp" \
  --palace "$RSS_ROOT/palace" --output "$RSS_ROOT/before.json"

# After applying the candidate, replace only the installed MemPalace wheel.
uv build --wheel --out-dir "$RSS_ROOT/after"
uv pip install --python "$RSS_ROOT/venv/bin/python" --reinstall --no-deps \
  "$RSS_ROOT/after/mempalace_code-1.16.5-py3-none-any.whl"
rssrun "$RSS_ROOT/venv/bin/python" benchmarks/remote_memory_bench.py \
  --executable "$RSS_ROOT/venv/bin/mempalace-code-mcp" \
  --palace "$RSS_ROOT/palace" --output "$RSS_ROOT/after.json"
rssrun "$RSS_ROOT/venv/bin/python" benchmarks/remote_memory_smoke.py \
  --executable "$RSS_ROOT/venv/bin/mempalace-code-mcp" \
  --palace "$RSS_ROOT/palace" --hf-home "$RSS_ROOT/hf" \
  --reference "$RSS_ROOT/before.json"
rssrun "$RSS_ROOT/venv/bin/python" benchmarks/embedding_memory_probe.py \
  --fixture benchmarks/minilm_runtime_compatibility_fixture.json \
  --vectors "$RSS_ROOT/vectors.npy"
# Probe ablations add --threads 1, --no-arena, or both to the baseline wheel.

rssrun env MEMPALACE_TEST_HF_HOME="$RSS_ROOT/hf" \
  "$RSS_ROOT/venv/bin/python" -m pytest tests/test_storage.py tests/test_searcher.py \
  tests/test_mcp_server.py tests/test_embedding_runtime.py -q -m "not needs_network"
"$RSS_ROOT/venv/bin/ruff" check mempalace_code/ tests/ scripts/ benchmarks/remote_memory*.py \
  benchmarks/embedding_memory_probe.py
"$RSS_ROOT/venv/bin/ruff" format --check mempalace_code/ tests/ scripts/ \
  benchmarks/remote_memory*.py benchmarks/embedding_memory_probe.py
rssrun "$RSS_ROOT/venv/bin/python" -m pyright --pythonpath "$RSS_ROOT/venv/bin/python"
rssrun "$RSS_ROOT/venv/bin/python" -m pyright -p pyrightconfig.strict.json \
  --pythonpath "$RSS_ROOT/venv/bin/python"
```

Compare `runs[*].results` exactly between the two benchmark JSON files and compare
probe NumPy arrays before disposal. The receipt records this run's actual
comparison, not an assumption based on an unchanged model name.

## Phase 2 proposal: one model owner, search-only stdio attachments

**Prototype authorized on 2026-12-09. Deployment and release remain unapproved.**
Applicable accepted LDR selection is explicitly empty: this repository has no
canonical `docs/decisions` root or accepted records. One proposal will live outside
that root; the operator owns acceptance. The prototype exercises the boundary below.

The smallest proposed boundary is one supervised, per-user search process for one
configured palace, with lightweight stdio attachments. The owner retains one
validated CPU model and one read-only palace handle. Reuse the existing handle's
committed-version refresh and table-replacement identity checks. No new database,
model format or persistent request store is needed. Existing palace/cache owners
retain their authority.

Lifecycle: start through one approved supervisor, serialize first model loading,
and expose readiness only after cache validation. A bounded queue and initially
one in-flight embedding bound working memory. Attachments have request IDs,
deadlines and disconnect cancellation; one failed client cannot block the queue.
Shutdown rejects new work, bounds draining and releases the model. Client count
does not create extra embedding workers or private fallback models.

Failure/recovery: a crash loses only in-flight reads. Attachments return an
explicit retryable unavailable response; they never report empty search success.
The supervisor restarts with bounded backoff, validates the same local cache and
reopens committed palace state. An explicit missing/damaged-cache error retains
the existing fetch-model recovery; startup does not silently download a model.
Read retries are safe, but no client request is automatically replayed across a
different configured palace or response routed to another attachment.

Security: initially use a local Unix socket in an owner-only directory, socket
mode 0600, with OS peer-identity validation. Stdio clients can attach through the
existing remote transport without opening a TCP listener. Share only within one
authorized principal and fixed palace; cross-user sharing needs a separate auth
decision. The shared endpoint admits only `mempalace_search`, validates schemas,
query/result sizes, queue bounds and deadlines, and rejects unknown methods/tools
and client-selected paths. It neither registers write tools nor forwards arbitrary
MCP requests. Preserve verbatim results and protect the socket as palace access.

Sizing estimate, **not a service benchmark**: the retained-model probe is about
323 MiB after 20 inferences; Lance query work adds overhead. Budget roughly
350–450 MiB for one bounded search owner plus 25–32 MiB per stdio attachment.
Eight attachments would be approximately 550–706 MiB aggregate RSS, versus about
1.9 GiB in phase 1. Sharing native library pages means summed PSS should be lower;
it must be measured in the approved prototype. Index size and concurrent batch
working buffers can raise the owner's footprint.

The retained-model probe's single-query inference took about 55–91 ms in that attribution
sample; model construction alone took about 225 ms. Reusing the model can avoid
that repeated construction, but storage/transport/queue latency remains. With one
active inference and eight arrivals, the last request might wait roughly
0.4–0.8 s just for embeddings, plus query and transport costs. No phase-2 latency
or throughput guarantee follows from this estimate.

## Shared search owner

The shared owner is opt-in through the installed MCP launcher. Its accepted
decision is [search.shared-owner, revision 1](../decisions/search/shared-owner.json),
accepted by the operator on 2026-12-10. No validator is pinned in this repository;
the JSON record does not imply machine validation or deployment approval.
[Project-scoped search](PROJECT_SEARCH.md) describes mandatory owner scoping,
identity v2, server-owned related groups, failure results and rollback.
The measurements below retain their original prototype scope and limitations.

```bash
# PALACE selects an existing disposable palace for prototype evaluation.
# Fetch explicitly before starting the offline owner, using its intended HF_HOME.
mempalace-code fetch-model
mkdir -p "$HOME/.cache"
RUN_DIR="$HOME/.cache/mempalace-search"
# The owner creates RUN_DIR with 0700; an existing directory must already be 0700.
# Foreground owner; run this argv under the future user supervisor.
mempalace-code-mcp --search-server "$RUN_DIR/search.sock" --palace "$PALACE"
# Each remote stdio client runs this attachment argv instead of the owner argv:
mempalace-code-mcp --tools=search --search-owner "$RUN_DIR/search.sock"
# Existing default (one model per active process) is unchanged:
mempalace-code-mcp --tools=search
```

The owner opens exactly one `create=False, read_only=True` store, requires an
existing table, and validates/loads its recorded model before announcing readiness
on stderr. It forces offline model loading even if the inherited environment is
online. It retains the existing installation maintenance lease and storage snapshot
fences/committed-version refresh, with no new data store. The attachment ignores
palace environment settings; the owner alone chooses the palace. It exposes exactly
`mempalace_search` using the existing MCP schema and response dialects. Shared hit
projection and ranking come from `searcher.py`; no private fallback exists.

Security/limits: a dedicated owner-created directory (0700), socket 0600 from bind
time, effective peer uid checks on both sides, owner lock preventing duplicate
binding/model initialization
at that endpoint. The directory must contain only this owner's socket name and
its `.lock` name; any other entry refuses startup without removing the socket.
Reserve both names exclusively for this owner, including across restarts. Other
services must use a separate directory: a bound socket before `listen()` can return
`ECONNREFUSED`, so a probe alone cannot prove that a same-user service is dead.
Stale sockets after a crash are replaced only in that dedicated directory while
holding the owner lock, after type/ownership/mode checks and an `ECONNREFUSED`
connection probe. A listening endpoint is refused. Shutdown removes only the
device/inode created by this instance.
Every directory from the filesystem root to the socket directory must be owned by
root or the current user and have no group/other write bits. Symlink components
are refused. On Darwin, every ancestor and the socket directory also undergo
an extended ACL check using ctypes `acl_get_fd_np(ACL_TYPE_EXTENDED)` on the pinned
directory descriptor, `acl_to_text` and `acl_free`; no subprocess output is parsed.
An allow entry granting write/add_file, append/add_subdirectory, delete,
delete_child, writeattr, writeextattr, writesecurity or chown to any principal
except the current user refuses the path. Group grants and unresolved principals
are treated as foreign. Deny entries, including the default everyone-deny-delete
ACL on `/Users`, are acceptable. An unreadable or malformed ACL refuses the path. Darwin
`ENOENT` on the already open descriptor represents an absent ACL and is accepted;
other retrieval errors refuse the path, following Apple’s
[descriptor retrieval](https://github.com/apple-oss-distributions/Libc/blob/main/posix1e/acl_file.c)
and [FILESEC_ACL handling](https://github.com/apple-oss-distributions/Libc/blob/main/gen/filesec.c).
Linux retains its ownership/mode checks. The API and text format follow Apple's
[ACL declarations](https://github.com/apple-oss-distributions/Libc/blob/main/include/sys/acl.h)
and [acl_to_text implementation](https://github.com/apple-oss-distributions/Libc/blob/main/posix1e/acl_translate.c).
Real macOS ACL verification remains a later qualification step; Linux unit tests
cover representative text, policy decisions and traversal only.
Shared sticky directories such as `/tmp` are refused too. Use a
trusted home/runtime tree; temporary fixture palaces may still live in `/tmp`.
The owner walks directories with `O_NOFOLLOW`, retains the directory descriptor,
and uses relative descriptor operations for the lock, stat and unlink. Binding
and connecting use the checked pathname; its ancestors cannot be renamed by an
untrusted user under this ownership policy. Same-uid processes remain trusted.
Non-sockets, wrong ownership and permissive paths are refused, not repaired.
There is no TCP listener. The private wire permits only `mempalace_search` and its declared arguments; it cannot
select a palace or dispatch arbitrary MCP requests. Requests are capped at 64 KiB,
owner wire responses at 1 MiB (including their envelope), stdio responses at 4 MiB,
query/filter strings at 10,000 characters, and results at 50. Deadlines are at most 30 seconds and cover
queueing. There are at most 32 admitted connections, sixteen waiting requests, one
active native query, one request per Unix connection, and one outstanding tool call
per attachment. Sixteen simultaneously searching sessions fit the default queue;
all waits still share the 30-second deadline. Excess work above capacity is
an explicit retryable `unavailable`, never an empty search success. Invalid/oversize
input is refused and oversize results produce `response_too_large`. UTF-8 bytes
actually sent are counted (`ensure_ascii=False`). Owner validation errors retain
the private request ID and map to JSON-RPC invalid params (`-32602`) in stdio,
including conflicting `limit`/`max_results` and local size errors. Oversized stdio
lines get a normal protocol error; the rest of that line is drained without
cancelling accepted work or consuming the next request. Empty/blank direct queries
are rejected. IDs must be UTF-8 encodable at intake; a rejected unpaired-surrogate
ID is echoed using safe JSON escapes in the protocol error. Unexpected per-request
exceptions return an error without terminating the single worker. Stdio writes the
validated UTF-8 bytes directly to binary stdout and flushes, regardless of its text
encoding. Search and response serialization both execute in the serial worker,
so the event loop does not perform unbounded result serialization.

EOF, MCP cancellation, socket disconnect or deadline cancels the request's future;
cancelled waiters release capacity immediately, expired work is skipped, and
completed cancelled results are discarded.
Already running native inference cannot be forcibly interrupted: it finishes
before the next native query. This also means a hung native call can occupy the
worker indefinitely; the supervisor must enforce a shutdown/kill grace period.
Each retained-handle table refresh also reads the palace model record. A change
from the loaded model (even at the same dimension) refuses search with a non-empty
error instructing the operator to restart the owner; it never embeds using the old
model after observing the change. Restart reopens the record and loads its model
offline. Startup failures print fixed reason codes and a safe recovery hint,
without exception text, palace paths or palace-derived model names.
There is no automatic replay after owner failure. An existing attachment reconnects
for its next explicit call and can recover after restart at the same endpoint.

Supervisor integration is **not implemented**. A future per-user launchd/systemd
owner would run the foreground owner argv above, with fixed absolute palace,
socket, executable and HF_HOME, umask 077, stderr logging, exactly one managed
instance, bounded restart backoff and a bounded termination grace (for example,
30 seconds before SIGKILL). Readiness is the stderr announcement after cache and
palace validation and socket bind, not merely a running PID. A missing cache must
be repaired by explicit `fetch-model`, not a supervisor download/retry loop. Do not
reuse a socket path for another palace while attachments still target it. A real
supervisor's exact policy, macOS runtime checks and deployment require later
operator decisions. SIGTERM closes the listener; ordinary shutdown removes its
socket, while SIGKILL leaves a guarded stale endpoint for the next owner.

### macOS qualification and draft LaunchAgent

The benchmark memory sampler also supports Darwin's native
`proc_pid_rusage(pid, RUSAGE_INFO_V0, ...)` through ctypes. `rss_kib` is
`ri_resident_size / 1024`; `phys_footprint_kib` is `ri_phys_footprint / 1024`.
Group totals sum the owner and every attachment, sampled immediately after the
completed first and twentieth search rounds. Physical footprint is macOS task
accounting, not Linux PSS; neither summed metric is a simultaneous peak. PSS,
high-water RSS, anonymous memory, thread counts and native-library mapping checks
are unavailable in this Darwin sampler and are reported as null. Linux sampling
remains unchanged. `tests/test_remote_memory_bench.py` checks native RSS and
footprint growth after touching a 32 MiB mapping, and failure for a nonexistent
pid on macOS.

The following is a **draft template, untested on launchd**. It is not installed
by qualification. Replace every `/ABS/...` path with the approved absolute path;
launchd does not expand shell variables or `~` in these values. Deployment must
separately approve the executable, palace, cache, log directory and supervisor
ownership. Pre-create the log directory; keep logs outside the dedicated socket
directory. Every socket ancestor must pass the owner's mode/ownership/ACL checks.
The owner creates only the final socket directory with 0700; reserve
`search.sock` and `search.sock.lock` there exclusively. Do not use `/tmp` or a
symlinked directory. Fetch the model explicitly before starting this offline job.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>local.mempalace.search-owner</string>
  <key>ProgramArguments</key>
  <array>
    <string>/ABS/VENV/bin/mempalace-code-mcp</string>
    <string>--search-server</string>
    <string>/ABS/USER/private-cache/mempalace-search/search.sock</string>
    <string>--palace</string><string>/ABS/PALACE</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>ExitTimeOut</key><integer>30</integer>
  <key>Umask</key><integer>63</integer>
  <key>EnvironmentVariables</key>
  <dict>
    <key>HF_HOME</key><string>/ABS/USER/model-cache</string>
    <key>HF_HUB_OFFLINE</key><string>1</string>
    <key>TRANSFORMERS_OFFLINE</key><string>1</string>
    <key>HF_HUB_DISABLE_TELEMETRY</key><string>1</string>
    <key>ORT_DISABLE_TELEMETRY</key><string>1</string>
  </dict>
  <key>StandardOutPath</key><string>/ABS/USER/logs/search-owner.out.log</string>
  <key>StandardErrorPath</key><string>/ABS/USER/logs/search-owner.err.log</string>
</dict>
</plist>
```

`KeepAlive` with `ThrottleInterval` proposes a minimum restart interval, not an
exponential backoff or readiness check. Persistent cache/path failures require
operator repair; the template would keep retrying. Readiness still requires the
owner's stderr announcement. Qualification emulates supervisor replacement with
SIGKILL and a new foreground process at the same socket while stdio attachments
stay open; this does not qualify launchd loading, shutdown grace or log rotation.

### Initial candidate installed-wheel measurements (historical)

Linux x86_64, Python 3.12.3, same public four-document/110-drawer fixture and model
as phase 1. Both modes use the **same installed prototype wheel**, fresh processes,
one disposable venv, and offline searches. Default mode has the rejected allocator
change removed. Results (ordered IDs, verbatim text, scores, filters, provenance)
were compared exactly before discarding payloads: 260 calls per mode matched.
None of the attachments mapped ONNX/tokenizers libraries at idle, after one search,
or after twenty. Memory samples include every attachment **and the owner**.

| Attachments | Mode | After 1 RSS / PSS MiB | After 20 RSS / PSS MiB | Warm p50 / p95 ms |
|---:|---|---:|---:|---:|
| 1 | Per-process | 320.9 / 307.9 | 302.0 / 288.9 | 411 / 492 |
| 1 | Owner + attachments | 400.2 / 375.7 | 408.8 / 384.3 | 196 / 333 |
| 4 | Per-process | 1178.4 / 759.0 | 1209.1 / 789.4 | 1035 / 1240 |
| 4 | Owner + attachments | 491.8 / 433.1 | 498.5 / 439.9 | 414 / 881 |
| 8 | Per-process | 2391.3 / 1429.7 | 2425.1 / 1462.3 | 1872 / 2422 |
| 8 | Owner + attachments | 600.1 / 494.8 | 607.4 / 502.4 | 756 / 1447 |

At eight attachments after twenty searches, the owner alone is 388.3 RSS /
374.9 PSS MiB and all attachments total 219.1 RSS / 127.5 PSS MiB (about 27.4 /
15.9 MiB each). Aggregate RSS falls 75.0%, PSS 65.6%. A single attachment costs
**more** memory than the default mode because the owner keeps the model resident.
RSS counts shared pages repeatedly; aggregate PSS divides them across processes.
One-attachment latency is sequential; eight-attachment latency is eight simultaneous
requests per query, twenty rounds, with no overlapping benchmark groups. Warm
percentiles use queries 2–20 (19/76/152 observations), nearest-rank p95 and median
p50; cold response times are retained separately in the receipt. Owner startup/model
loading precedes attachment queries, so its first response excludes that startup.
This is a small-fixture sizing observation, not a macOS performance guarantee.

The public-safe [prototype receipt](../task-evidence/search-owner-prototype-2026-12-09.json)
retains per-process RSS/PSS samples, latencies, payload comparison hashes, fixture
and wheel identities, dependencies, failure results and check summaries. No user
palace, AI client, private paths or credentials are retained.

Reproduce with the repository's existing build tools and disposable environments:

```bash
PROTO_ROOT="$(mktemp -d)"
export UV_CACHE_DIR="$PROTO_ROOT/uv-cache"
# SOCKET_ROOT must be a short, dedicated 0700 directory under trusted ancestors.
# Select it before redirecting HOME; it must not be below /tmp or a symlink.
# Ancestors must be root/current-user owned, without group/other write permissions.
: "${SOCKET_ROOT:?set a trusted socket benchmark directory}"
uv build --wheel --out-dir "$PROTO_ROOT/dist"
uv venv --python 3.12 "$PROTO_ROOT/venv"
uv pip install --python "$PROTO_ROOT/venv/bin/python" \
  "$PROTO_ROOT/dist/mempalace_code-1.16.5-py3-none-any.whl[dev,spellcheck,treesitter]"
export HOME="$PROTO_ROOT/home" HF_HOME="$PROTO_ROOT/hf"
export HF_HUB_DISABLE_TELEMETRY=1 ORT_DISABLE_TELEMETRY=1
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN MEMPALACE_PALACE_PATH
mkdir -p "$HOME" "$PROTO_ROOT/fixture"
cp README.md docs/OFFLINE_USAGE.md docs/HOW_SEARCH_WORKS.md \
  docs/BACKUP_RESTORE.md "$PROTO_ROOT/fixture/"
"$PROTO_ROOT/venv/bin/mempalace-code" fetch-model
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
"$PROTO_ROOT/venv/bin/mempalace-code" --palace "$PROTO_ROOT/palace" \
  init "$PROTO_ROOT/fixture" --yes --skip-model-download
"$PROTO_ROOT/venv/bin/mempalace-code" --palace "$PROTO_ROOT/palace" \
  mine "$PROTO_ROOT/fixture" --wing public-docs
"$PROTO_ROOT/venv/bin/python" benchmarks/search_owner_bench.py \
  --executable "$PROTO_ROOT/venv/bin/mempalace-code-mcp" \
  --palace "$PROTO_ROOT/palace" --socket-root "$SOCKET_ROOT" \
  --output "$PROTO_ROOT/comparison.json"
# This smoke adds one committed drawer to its disposable fixture palace.
"$PROTO_ROOT/venv/bin/python" benchmarks/search_owner_smoke.py \
  --executable "$PROTO_ROOT/venv/bin/mempalace-code-mcp" \
  --palace "$PROTO_ROOT/palace" --socket-root "$SOCKET_ROOT" \
  --output "$PROTO_ROOT/failures.json"
"$PROTO_ROOT/venv/bin/python" benchmarks/search_owner_burst.py \
  --executable "$PROTO_ROOT/venv/bin/mempalace-code-mcp" \
  --palace "$PROTO_ROOT/palace" --socket-root "$SOCKET_ROOT" \
  --output "$PROTO_ROOT/bursts.json"
```

### Initial candidate failure and validation evidence (historical)

The installed wheel passed: owner SIGKILL produces MCP `isError` with retryable
`unavailable`; the same attachment works after restart; restart reads a newly
committed drawer; MCP cancellation leaves the attachment responsive; stdin EOF
and disconnect leave the owner usable; both MCP and raw socket refuse write tools;
a 24-request burst executes nine and rejects fifteen as retryable unavailable;
permissive socket mode is refused; missing cache refuses startup with explicit
`fetch-model` recovery even under inherited online flags, without creating a cache;
non-search attachment profiles are refused. Offline deterministic tests additionally
cover wrong uid (mocked), directory/socket type and permission checks, symlinks,
invalid schemas/oversize queries, result bounds, queued expiration/cancellation,
single-worker serialization, duplicate endpoint refusal and retained-handle
committed-version refresh. The macOS xucred shape has a mock test only; no other
uid was impersonated and no macOS host was accessed.

Final checks: **842 passed**, one existing cleanup warning; `ruff check` passed,
`ruff format --check` passed (242 files), both normal and strict Pyright passed
with zero errors or warnings. Exact affected pytest modules, `-m "not needs_network"`,
and lint/type commands are recorded in the receipt. Independent review
is arranged separately by the coordinator; no reviewer was launched by this task.

## Review fixes and coordinator qualification

Functional socket tests simulate trusted ancestors because the execution sandbox
maps the filesystem root to an unmapped uid. Separate security tests exercise the
real ownership/mode predicate, refusal before creating a directory under an unsafe
ancestor, symlinks and Darwin ACL decisions. The runtime check is preserved.
These tests do not qualify the sandbox as a safe deployment layout.

The coordinator measured revision `3db66bd7` outside that sandbox using the installed
wheel (SHA-256 `61988da0ed0267ba0a8028204a428df1c56aab22a9335334e3dc7f8eaa008ccb`).
Build, install, explicit model fetch, fixture init/mine, comparison, recovery smoke
and burst commands all exited 0. Linux x86_64, Python 3.12.3, 110-drawer public
fixture; 260 calls per mode had identical ordered results for 1/4/8 attachments.
Memory includes the owner and all attachments; attachments never loaded embedding
native libraries. Commands and sampling semantics are the same as above.

| Attachments | Mode | After 1 RSS / PSS MiB | After 20 RSS / PSS MiB | Warm p50 / p95 ms |
|---:|---|---:|---:|---:|
| 1 | Per-process | 304.0 / 290.5 | 297.4 / 284.0 | 525 / 640 |
| 1 | Owner + attachments | 399.9 / 375.2 | 408.5 / 383.8 | 264 / 385 |
| 4 | Per-process | 1176.0 / 756.1 | 1198.9 / 778.9 | 1324 / 1724 |
| 4 | Owner + attachments | 485.6 / 426.4 | 492.9 / 433.8 | 714 / 1388 |
| 8 | Per-process | 2351.8 / 1389.2 | 2416.3 / 1453.2 | 2177 / 3018 |
| 8 | Owner + attachments | 595.9 / 490.9 | 603.0 / 498.0 | 1245 / 2461 |

At eight attachments after twenty searches, aggregate RSS falls 75.0%, PSS 65.7%.
A single attachment still costs more memory than the default per-process mode.

| Real stdio attachments | Served | Retryable unavailable | Served p50 / p95 seconds |
|---:|---:|---:|---:|
| 10 | 10 | 0 | 1.36 / 2.59 |
| 16 | 16 | 0 | 2.88 / 5.04 |
| 24 | 17 | 7 | 2.77 / 5.04 |

The 16-session target passed. The above-capacity group matches one active plus
sixteen queued calls. Every overload response checks both `error_code` and
`retryable`. Recovery smoke passed owner kill/restart on the same attachment,
committed-state reopening, MCP cancellation, stdio disconnect, unsafe socket
refusal, raw/MCP write-tool refusal, non-search-profile refusal, and missing-cache
refusal without download. Wrong uid remains mocked coverage only.

The coordinator's prepared full-suite run completed with **7319 passed, 7 failed,
11 skipped, 1 deselected**. All seven failures reproduce identically on base
`ac3754eb` with the same dependencies. The backup `child-symlink` case fails only
under umask 0002; both base and head pass it under 0022. The other six are watcher
CLI/root-marker cases and backend invalid-filter classification. These are
pre-existing failures outside this correction scope. Earlier environment-related
runs remain historical evidence in the receipt, superseded by this prepared run
and base comparison.

The final local corrections add regression tests for invalid-ID isolation,
unexpected worker exceptions, real UTF-8 stdout bytes under ASCII/Latin-1,
dedicated-directory refusal with a bound non-listening socket, stale replacement,
and Darwin ACL parsing/traversal. Their check results are recorded in the
receipt's `final_fix_round` entry. These source changes follow the measured
revision: the coordinator will repeat installed-wheel measurements outside the
sandbox afterwards. No final-revision wheel measurement or real macOS check is
claimed here. The narrative LDR remains a proposal; no reviewer was launched.

## Remaining deployment work

Qualify this exact owner/attachment protocol on an authorized disposable macOS
host: real LOCAL_PEERCRED behavior/refusal in both directions, 0700/0600 paths,
extended ACL refusal/allow decisions on ancestors and the socket directory,
SIGKILL/stale socket recovery in a dedicated directory, committed-state visibility, model cache startup,
RSS and sequential/concurrent latency with realistic index sizes. Linux PSS is
not available through the same `/proc` method on macOS; use a native measurement
method and identify its semantics. Select a per-user launchd configuration,
restart/backoff/readiness and termination policy, socket directory and palace/cache
bindings under deployment authority. Coordinator independent review and operator
LDR acceptance remain separate. No supervisor was installed, no real palace was
opened, and no release/version/install on the host was changed.

## Historical phase-1 limits

The rejected phase-1 optimization reduced **steady retained pages**, not live model size
or initial model-loading peak. Unsupported allocators got no memory reduction.
`malloc_trim` is process-wide and may trade allocation reuse for page faults on
the next search; shared-host latency samples are not proof of a speedup. The
1/4/8 tests cover a small documentation fixture, not a large deployed index,
memory pressure, other operating systems or every allocator/version combination.
There is no hosted/deployed service verification and no change to a real palace.

Project scoping for both search routes is documented in
[Project-scoped search](PROJECT_SEARCH.md), including the versioned client
identity contract, server-owned relations, failure results and scoped rollback.
