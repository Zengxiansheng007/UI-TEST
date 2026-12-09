# CR-20261209-185 - Shared exploration observation

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | [UI-TEST #85](https://github.com/Zengxiansheng007/UI-TEST/issues/85) |
| Baseline | `2e7a0e286b17fd2f3f0e4db5d83b1a9445e1b82c` |
| Author | Codex |

## Summary

The Midscene producer delegates stage delivery to the report capability. Its existing readback helper additionally verifies declared visible control labels and values, and can arm a passive listener around a caller-owned Chrome action.

## Context And Problem

The existing observation helper already verified page and interface behavior in an active page.

## Sections Changed

Updated the producer wrapper and extended scoped control readback for value and label expectations.

## Decision And Alternatives

The shared reader observes the page supplied by its caller. The Chrome child explicitly binds the existing business tab.

## Impact Analysis

Midscene retains the same wrapper and stage identity. The new child uses the shared observer with independently bound Playwright.

## Validation Evidence

- Route selection, interruption and controlled publication run through the selected workflow in [test_exploration_route.py](../../../../../ui-test/tests/test_exploration_route.py).
- Same-document identity is covered in [chrome_page.test.cjs](../../../../../explore-chrome/tests/chrome_page.test.cjs).
- Live official MCP qualification is tracked with #85 in the development checkout. Controlled fixtures in the repository exercise publication and verifier behavior.

## Safety And Privacy

The current approval binds the plan and data. The observer checks only scoped labels, values, visible results and naturally produced responses on the existing tab. Stage publication uses the shared sensitive-field scan.

## Risks And Follow-up

Native tool discovery and current-tab capability depend on the configured host. Later tickets cover complex target selection, formal report lineage and P1 reuse.
