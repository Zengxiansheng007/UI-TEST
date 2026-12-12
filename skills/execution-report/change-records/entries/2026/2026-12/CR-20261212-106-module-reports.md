# CR-20261212-106 - Module reports

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, core-skill-md, safety-and-governance |
| Source | UI-TEST #106, parent #95, R01, R10, S02, S03 |
| Baseline | a3cd089d49ed580b6df10d62451991c7dbd75794 |
| Author | Codex |
| Related Records | CR-20261212-105 |

## Summary

Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration.

## Context And Problem

Moving a report away from the stage could strand the workflow, attempts, shared origin links and image references.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/execution-report/SKILL.md | execution-report | Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration. |
| skills/execution-report/scripts/__init__.py | execution-report | Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration. |
| skills/execution-report/scripts/module_report.py | execution-report | Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration. |
| skills/execution-report/scripts/observations.py | execution-report | Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration. |
| skills/execution-report/scripts/stage_footer.py | execution-report | Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration. |
| skills/execution-report/scripts/stage_report.py | execution-report | Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration. |
| skills/execution-report/tests/test_daily_images.py | execution-report | Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration. |
| skills/execution-report/tests/test_module_reports.py | execution-report | Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration. |

## Decision And Alternatives

Use the existing stage registration for lookup. Keep execution records and durable screenshots at their original base.

## Detailed Change

Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration.

## Impact Analysis

The report owner provides a single canonical URL for the selected product. Historical stage-local reports remain readable. No new catalog or browser action is required.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Classification and stage links | pytest on selected suite | 4/4 initial and 28/28 focused checks passed | #106 slice1.log, slice2.log |
| Real CLI and stale image | runtime-verify | Passed both CLI assertions in runtime-7a66c7 | #106 runtime evidence |
| Skill structure and scan | validate_create_skill.py --require-change-records | See per-package validation findings and the changed-file scan | #106 validation and scan logs |
| Evidence replay | public47 and c96a copies | Two formal cases, two Midscene cases and one Chrome case retrieved | #106 evidence-0076ee/result.json |

## Safety And Privacy

Only synthetic local tests and isolated copies. No live model, project release, remote publication or global installation.

## Risks And Follow-up

Candidate only. Cross-module navigation, portable exports and archive recovery have separate acceptance. No new live business test or independent reviewer in this task.
