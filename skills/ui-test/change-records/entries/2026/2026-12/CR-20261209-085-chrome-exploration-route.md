# CR-20261209-085 - Chrome exploration choice

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | core-skill-md, references-and-assets, scripts-and-validation, downstream-and-handoff |
| Source | [UI-TEST #85](https://github.com/Zengxiansheng007/UI-TEST/issues/85) |
| Baseline | `2e7a0e286b17fd2f3f0e4db5d83b1a9445e1b82c` |
| Author | Codex |

## Summary

The main Packet uses one exploration stage. The current round selects Chrome or the existing Midscene child. An approved Chrome handoff reserves the run and returns to the main workflow after publication.

## Context And Problem

The routing contract previously assumed Midscene for all planned exploration.

## Sections Changed

The main Skill, capability catalog, workflow, routing CLI and route tests handle the current round's executor.

## Decision And Alternatives

The existing Packet stays the authority for the exploration stage. The per-round executor is carried by the workflow request.

## Impact Analysis

Legacy explicit explore and the default keep the existing Midscene owner; stage publication returns to the main workflow.

## Validation Evidence

- Route selection, interruption and controlled publication run through the selected workflow in [test_exploration_route.py](../../../../../ui-test/tests/test_exploration_route.py).
- Same-document identity is covered in [chrome_page.test.cjs](../../../../../explore-chrome/tests/chrome_page.test.cjs).
- Live official MCP qualification is tracked with #85 in the development checkout. Controlled fixtures in the repository exercise publication and verifier behavior.

## Safety And Privacy

The current approval binds the plan and data. The observer checks only scoped labels, values, visible results and naturally produced responses on the existing tab. Stage publication uses the shared sensitive-field scan.

## Risks And Follow-up

Native tool discovery and current-tab capability depend on the configured host. Later tickets cover complex target selection, formal report lineage and P1 reuse.
