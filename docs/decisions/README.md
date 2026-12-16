# Accepted decisions

This root contains operator-accepted `ldr/v1` records. Acceptance and lifecycle
changes belong to the operator; a proposal or successful structural check does
not grant acceptance. Keys map to paths (`search.shared-owner` becomes
`search/shared-owner.json`). Git retains prior revisions and proposals.

No LDR validator is pinned here. Use existing source references and fitness tests;
do not treat these records as evidence that machine admission has run.

## Applicability to repairs

For each task, compare the intended behavior and changed surfaces with every
active record at the integration commit. Select a record if the repair affects
its invariant, owner, covered files or projections, including through callers.
Record each matching key, revision and committed source in the task.

See [AGENTS.md](../../AGENTS.md) for the empty selection rule. If no record
matches, use an empty selection only when the repair restores an existing
contract under the same owner.
For example, restoring captured file bytes after a failed initialization
preserves the existing rollback contract. Record the commit, empty selection
and reason in the task. Repeat the comparison if the base or scope changes.

An unreadable record, uncertain applicability or missing decision for a new
contract, ownership boundary or recovery mechanism blocks the dependent change.
