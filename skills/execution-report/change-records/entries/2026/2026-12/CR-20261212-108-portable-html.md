# CR-20261212-108 - Portable HTML

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #108, parent #95 R11 and R12 |
| Baseline | 6b035286eaea63f95293fa81e059c4aa8d95dceb |
| Author | Codex |
| Related Records | CR-20261212-105, CR-20261212-106 |

## Summary

Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point.

## Context And Problem

An isolated copy of a daily report has no access to its original screenshots.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/execution-report/SKILL.md | execution-report | Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point. |
| skills/execution-report/scripts/__init__.py | execution-report | Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point. |
| skills/execution-report/scripts/portable_report.py | execution-report | Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point. |
| skills/execution-report/tests/test_portable_report.py | execution-report | Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point. |

## Decision And Alternatives

Preserve the registered daily HTML and its embedded viewer. Replace verified screenshot references only in the explicit copy. Keep the original stage, module, outcomes and attempts.

## Detailed Change

Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point.

## Impact Analysis

The output has its own delivery marker. It cannot replace the stage record, daily report, original files or archive.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Report reader | pytest | 19 passed | #108 pytest-verified.log |
| CLI | runtime-verify | Full, missing and altered daily report checked | #108 runtime-0aa257/qualification/result.json |
| Offline review | Isolated Chrome | Five files checked in offline Chrome | #108 offline-a38601/result.json |
| Skill | validate_create_skill.py --require-change-records | Validated candidate, no sensitive patterns found | #108 validation logs, scan-final.json |

## Safety And Privacy

Only isolated local samples and approved review image bytes. No business action or global installation.

## Risks And Follow-up

Candidate for integration. Archived or unregistered legacy HTML lacks the current stage binding. No fresh business session or external model verification.
