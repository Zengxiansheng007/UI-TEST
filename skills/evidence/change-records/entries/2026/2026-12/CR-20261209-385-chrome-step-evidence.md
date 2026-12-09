# CR-20261209-385 - Chrome step evidence

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | evidence |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | [UI-TEST #85](https://github.com/Zengxiansheng007/UI-TEST/issues/85) |
| Baseline | `2e7a0e286b17fd2f3f0e4db5d83b1a9445e1b82c` |
| Author | Codex |

## Summary

Use the shared exploration-stage identity for step indexing and preserve the original observation pointers and unexecuted stage boundary.

## Context And Problem

The evidence index handled run-result V5 and Midscene-only observations.

## Sections Changed

Updated step indexing to accept the registered Chrome exploration identity.

## Decision And Alternatives

Reuse the same identity checks and JSON pointers for both exploration methods.

## Impact Analysis

The empty step index for a blocked preflight remains a faithful projection of the stage stop.

## Validation Evidence

- Route selection, interruption and controlled publication run through the selected workflow in [test_exploration_route.py](../../../../../ui-test/tests/test_exploration_route.py).
- Same-document identity is covered in [chrome_page.test.cjs](../../../../../explore-chrome/tests/chrome_page.test.cjs).
- Live official MCP qualification is tracked with #85 in the development checkout. Controlled fixtures in the repository exercise publication and verifier behavior.

## Safety And Privacy

The current approval binds the plan and data. The observer checks only scoped labels, values, visible results and naturally produced responses on the existing tab. Stage publication uses the shared sensitive-field scan.

## Risks And Follow-up

Native tool discovery and current-tab capability depend on the configured host. Later tickets cover complex target selection, formal report lineage and P1 reuse.
