# CR-20261212-107 - Shared reports

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, core-skill-md, safety-and-governance |
| Source | UI-TEST #107, #95 R09 and S07 |
| Baseline | 6b035286eaea63f95293fa81e059c4aa8d95dceb |
| Author | Codex |
| Related Records | CR-20261212-106 |

## Summary

Resolve start modules from approved cases, create checked links and retarget them after correction.

## Context And Problem

One stage may contain distinct case branches starting from different modules. Receipt order can differ from approval order.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/execution-report/SKILL.md | execution-report | Resolve start modules from approved cases, create checked links and retarget them after correction. |
| skills/execution-report/scripts/__init__.py | execution-report | Resolve start modules from approved cases, create checked links and retarget them after correction. |
| skills/execution-report/scripts/module_report.py | execution-report | Resolve start modules from approved cases, create checked links and retarget them after correction. |
| skills/execution-report/scripts/stage_report.py | execution-report | Resolve start modules from approved cases, create checked links and retarget them after correction. |
| skills/execution-report/tests/test_batch_reader.py | execution-report | Resolve start modules from approved cases, create checked links and retarget them after correction. |
| skills/execution-report/tests/test_shared_report.py | execution-report | Resolve start modules from approved cases, create checked links and retarget them after correction. |

## Decision And Alternatives

Preserve the stage and one canonical report. Create relative links at the remaining confirmed modules. Keep old links usable after a classification correction.

## Detailed Change

Resolve start modules from approved cases, create checked links and retarget them after correction.

## Impact Analysis

Read report_ref for the body and report_owner.entry_refs for project-relative links. The project catalog still registers one stage. Old sealed batches retain their original journal order for offline review. Historical records without additional module entries remain readable.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Ownership, classification and retry | pytest | 30 passed, including the original journal-order rebuild | #107 shared-report tests and regression logs |
| Success and unrelated file conflict | runtime-verify | Both CLI assertions passed in runtime-8defb3 | #107 runtime evidence |
| Versions, original indexes and V5 | public47 offline copies | One exploration and two controlled formal records read back in replay-7505ba66 | #107 replay evidence |
| Change records and secrets | validate_create_skill.py --require-change-records and local scan | Both structure checks passed. No sensitive-data findings | #107 validation logs and scan.json |

## Safety And Privacy

No additional browser request or business action. Use local synthetic cases and copies of existing sealed evidence.

## Risks And Follow-up

This is a local candidate. Separate tickets cover archiving and restoring module entries. Historical stages without approved module information do not acquire inferred affiliations.
