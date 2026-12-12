# CR-20261212-109 - Catalog lookup and replay

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | run-catalog |
| Change Type | fixed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #109 and #95 S01, S04, S05, S06, S08 |
| Baseline | 797f380e4c595a2e0e809a05e58901374eafcf9c |
| Author | Codex |
| Related Records | CR-20261212-106 |

## Summary

Align project queries with the reader and keep recovered version and evidence gaps traceable.

## Context And Problem

An old Chrome attempt carried a checked plan but no SQL version. Command users could not retrieve the same selection as the project reader. Missing evidence fields could leave a completed attempt looking fully documented.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | Lookup | Identify a business case and open original evidence |
| scripts/project_catalog.py | CLI | Accept date, category, method, status and version |
| scripts/lookup.py | Query | Apply the combined filters to one attempt and list missing references |
| scripts/run_catalog.py | Rebuild | Project verified single and batch Chrome plan metadata |
| tests/test_lookup.py | CLI and producer tests | Cover dates, versions, evidence and recovery |

## Decision And Alternatives

Use existing stage routes, attempts and version bindings. Read the original plan only in its stage folder. Preserve the durable record and its business status.

## Detailed Change

Retain the original --stage identifier and JSON plan references. Query SQL using bound values. Derive plan links only from matching digest and case identities, never from an arbitrary HTML copy.

## Impact Analysis

Queries now surface absent execution and evidence references for actual attempts. Reserved cases continue to report zero attempts. A missing plan, a changed plan or a duplicate identity cannot supply a recovered version.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Test-first checks | pytest on run-catalog/tests | Three failure and correction pairs | #109 red through green3 |
| Historical catalog | Isolated original and derived public sample copies | One formal report and two cases on registration and refresh | #109 rebuild-18c3d7 |
| Candidate | Runtime verification, package regression, validator and sensitive-data scan | See local qualification and review receipts | #109 runtime, regression, validation and scan logs |

## Safety And Privacy

Read only local isolated fixtures and approved copies of historical evidence. Store identifiers, references and digests. Business field values and screenshot bytes stay outside SQLite.

## Risks And Follow-up

The browser check concerns the local catalog. Same-branch timing, database interruption and active script changes are controlled examples. Original historical source locations may be unavailable. Opening a current review image requires the matching index and digest. No installation or publication is implied.
