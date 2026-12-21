# Commit Checkpoint — Shared Procedure

Owns staging, commit, and amend admission for all skills. Calling a skill,
reviewing a diff, planning, verification, or approving one Git action does not
authorize another action.

## Read-Only Admission

Run admission before requesting mutation authority, in this order:

1. Resolve the exact repository root and Git directory. Stop on an unknown,
   mismatched, linked-to-an-unexpected-repository, or non-Git target.
2. Read `HEAD`, branch, `git status --porcelain`, unstaged diff, staged diff,
   and the admitted task state. State the exact intended paths; preserve
   unrelated or owner-unknown changes.
   Reconcile the task state and Git path sets explicitly. Set `state_file` to the
   exact admitted path. Only for a new task without an explicit path, unset
   `state_file` and set `task_slug` to the verified slug. Stop if a resumed task lacks its admitted path or state file.

   ```bash
   # The admitted path always takes precedence.
   if [ -z "${state_file:-}" ] && [ -n "${task_slug:-}" ]; then
     state_file="/tmp/claude-task-state-${task_slug}.json"
   fi
   if [ -z "${state_file:-}" ]; then
     echo "ERROR: exact task state path or task slug required" >&2
     exit 1
   fi
   if [ -e "$state_file" ]; then
     if ! python -c 'import json, sys; from pathlib import Path; files = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["modified_files"]; valid = isinstance(files, list) and all(isinstance(item, str) for item in files); sys.exit(1) if not valid else print(*sorted(set(files)), sep="\n")' "$state_file" 2>/dev/null; then
       echo "ERROR: invalid task state" >&2
       exit 1
     fi
   fi
   git diff --name-only && git diff --name-only --cached
   git status --porcelain
   ```

   Compare the exact lists. A task-state path absent from Git state must be
   investigated before staging; a Git path absent from the task state must be
   verified as intentional or treated as owner-unknown. If another agent has
   an uncommitted edit to an intended path, stop and coordinate; do not
   overwrite or stage that path.
3. Resolve the live owner. Verify the active task, session and exact path authority
   against worktrees, running jobs, processes and open files.
   Active, stale, contradictory, or unknown ownership stops before staging.
4. For a remote action, bind the literal remote name, URL, full destination ref,
   and 40-hex local SHA. Normalize the URL to `owner/repository`. For GitHub,
   require `gh repo view --json nameWithOwner,isPrivate`; `nameWithOwner` must
   equal the normalized identity and `isPrivate` must match the declared target.
   Unknown identity, visibility, ref, or SHA stops before authority is requested.
5. State the exact staged content and exact commit message or amend command.
   Re-read the index and `HEAD` immediately before requesting authority.

Public targets and release intent leave this checkpoint read-only and route to
`.claude/skills/release/SKILL.md`. This procedure never substitutes for release
admission or publication authority.

Before staging any public diff, run the canonical safety scan:

```bash
python scripts/public_safety_scan.py --tracked --staged
```

Review any reported false positive explicitly. Never publish raw review logs,
private benchmark results, local absolute paths, private remotes, or
customer/project identifiers.

## Mutation Admission

Request a separate current authority immediately before each mutation:

- staging authority: exact repository, observed `HEAD`, observed status, and
  complete path list;
- commit authority: exact repository, index tree, parent SHA, and message;
- amend authority: exact repository, current `HEAD`, replacement index tree,
  complete command, and message;
- ordinary-push authority: exact repository, remote identity, visibility, full
  destination ref, local SHA, observed remote SHA, and exact push command.

An authority token is valid for one named mutation attempt only.
It is consumed when the command starts, including failure or ambiguous outcome. It is invalid
after any path, index, `HEAD`, owner, remote, ref, SHA, visibility, command,
message, or observed state changes. Authority never carries across steps,
retries, reordered commands, invocations, repositories, or skills.

## Execute One Authorized Action

For staging, use `git add -- <exact paths>` only. Never use `git add .` or
`git add -A`. Inspect `git diff --cached --name-only` and the staged patch after
the attempt.

For commit or amend, execute only the authorized command, then inspect `HEAD`,
the index, status, and commit contents. If the outcome is ambiguous, do not
retry. Read post-state, report it, and request fresh authority for the one
remaining action.

Local evidence such as `.tasks/`, `.protocols/`, `docs/audits/`, task state, and
provider output stays unstaged unless separate tracked-publication authority
names the exact sanitized paths. Never clear local evidence as part of commit or
amend authority.

## Result

Report admitted predicates, the exact action attempted, its post-state, and any
remaining action. Do not automatically stage, commit, amend, push, clear state,
or repair a mismatch.
