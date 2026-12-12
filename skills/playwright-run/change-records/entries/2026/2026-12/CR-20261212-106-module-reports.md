# CR-20261212-106 - Module reports

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | playwright-run |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #106, parent #95, R01, R10, S02, S03 |
| Baseline | a3cd089d49ed580b6df10d62451991c7dbd75794 |
| Author | Codex |
| Related Records | CR-20261212-105 |

## Summary

Return the same stage URL for dispatch, interruption and standalone session delivery. Keep the interrupted batch and the unstarted rows together.

## Context And Problem

Moving a report away from the stage could strand the workflow, attempts, shared origin links and image references.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/playwright-run/scripts/dispatcher.py | playwright-run | Return the same stage URL for dispatch, interruption and standalone session delivery. Keep the interrupted batch and the unstarted rows together. |
| skills/playwright-run/scripts/pytest_runtime_plugin.py | playwright-run | Return the same stage URL for dispatch, interruption and standalone session delivery. Keep the interrupted batch and the unstarted rows together. |
| skills/playwright-run/tests/test_formal_budget.py | playwright-run | Return the same stage URL for dispatch, interruption and standalone session delivery. Keep the interrupted batch and the unstarted rows together. |
| skills/playwright-run/tests/test_playwright_run.py | playwright-run | Return the same stage URL for dispatch, interruption and standalone session delivery. Keep the interrupted batch and the unstarted rows together. |
| SKILL.md | Formal reader | Resolve the selected suite's original network rules and report reference. |

## Decision And Alternatives

Use the existing stage registration for lookup. Keep execution records and durable screenshots at their original base.

## Detailed Change

Return the same stage URL for dispatch, interruption and standalone session delivery. Keep the interrupted batch and the unstarted rows together.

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
