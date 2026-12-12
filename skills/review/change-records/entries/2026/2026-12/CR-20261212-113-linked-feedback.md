# CR-20261212-113 - Verify filtered row order

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | review |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #113 second independent review |
| Baseline | d853fe6b4fa1e6de7cc38a9b32d6aa9472645dab |
| Author | Codex |
| Related Records | CR-20261212-113 in execution-report |

## Summary

Reconstruct the optional two-row projection for a report index before comparing it with its source.

## Context And Problem

A valid index containing snapshot evidence differed from a generic redacted CLI summary.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/__init__.py | review_file | Check optional row evidence against the original observations and snapshot stream. |

## Decision And Alternatives

Recompute evidence rather than ignoring additional fields. Keep legacy redacted indexes unchanged.

## Detailed Change

Use the selected suite report reader to verify original identity and derive only the matched rows for comparison.

## Impact Analysis

The API and redacted finding format are unchanged. Original files are never rewritten.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Correct and altered excerpt | pytest and runtime-verify | See #113 evidence | green-review-index.log and runtime-excerpt receipts |
| Change records | validate_create_skill.py | See candidate checks | excerpt-review-records.log |

## Safety And Privacy

No log link, raw response, request, browser action or network replay. The user-facing review result contains no row labels.

## Risks And Follow-up

If the snapshot stream is missing, an index claiming matching excerpts cannot be verified.
