# CR-20261212-106 - Module reports

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, core-skill-md |
| Source | UI-TEST #106, parent #95, R01, R10, S02, S03 |
| Baseline | a3cd089d49ed580b6df10d62451991c7dbd75794 |
| Author | Codex |
| Related Records | CR-20261212-105 |

## Summary

Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command.

## Context And Problem

Moving a report away from the stage could strand the workflow, attempts, shared origin links and image references.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/ui-test/SKILL.md | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/scripts/ui_test_core/stage_delivery.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/scripts/ui_test_core/stage_origin.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/scripts/ui_test_core/workflow.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/scripts/ui_test_suite.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/tests/test_codex_dispatch.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/tests/test_dual_exploration_catalog.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/tests/test_exploration_route.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/tests/test_formal_read_only.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/tests/test_selected_workflow.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/tests/test_stage_report_attempts.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/tests/test_stage_write_budget.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |
| skills/ui-test/tests/test_unknown_exploration_handoff.py | ui-test | Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command. |

## Decision And Alternatives

Use the existing stage registration for lookup. Keep execution records and durable screenshots at their original base.

## Detailed Change

Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command.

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
