# CR-20261209-285 - Chrome stage report

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | [UI-TEST #85](https://github.com/Zengxiansheng007/UI-TEST/issues/85) |
| Baseline | `2e7a0e286b17fd2f3f0e4db5d83b1a9445e1b82c` |
| Author | Codex |

## Summary

The common exploration publisher reads Chrome and historical Midscene originals, publishes the step index and produces one report per run. Chrome entries expose the source plan and tab-bound step attributions.

## Context And Problem

The report adapter previously accepted only Midscene exploration originals.

## Sections Changed

Updated observation adaptation, stage report labels, case navigation and source-plan links.

## Decision And Alternatives

Both exploration producers use one publication path, preserving the original stage identity and the existing screenshot receipts.

## Impact Analysis

Chrome reports use case and branch labels without requiring a pytest node identifier. Formal reports continue to render their node identifiers.

## Validation Evidence

- Route selection, interruption and controlled publication run through the selected workflow in [test_exploration_route.py](../../../../../ui-test/tests/test_exploration_route.py).
- Same-document identity is covered in [chrome_page.test.cjs](../../../../../explore-chrome/tests/chrome_page.test.cjs).
- Live official MCP qualification is tracked with #85 in the development checkout. Controlled fixtures in the repository exercise publication and verifier behavior.

## Safety And Privacy

The current approval binds the plan and data. The observer checks only scoped labels, values, visible results and naturally produced responses on the existing tab. Stage publication uses the shared sensitive-field scan.

## Risks And Follow-up

Native tool discovery and current-tab capability depend on the configured host. Later tickets cover complex target selection, formal report lineage and P1 reuse.
