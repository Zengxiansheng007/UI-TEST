# CR-20261209-928 - Bind Chrome dispatch to the approved Packet steps

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | [UI-TEST #84](https://github.com/Zengxiansheng007/UI-TEST/issues/84) integration review |
| Baseline | `1b9175ed4a3c87d8889037f2d737c8eda9a45ea6` |
| Author | Codex |

## Summary

Check native operations against Packet actions and risk, and verify the approved intent and postcondition before creating the workflow claim.

## Context And Problem

A same-ID Chrome plan could increase or change the Packet's approved interaction before it reached the child.

## Sections Changed

| File | Change |
|---|---|
| scripts/ui_test_core/workflow.py | Reject mismatched Chrome steps with the same ID before dispatch. |
| references/selected-workflow.md | Describe the Packet and runner binding. |

## Decision And Alternatives

Check the approved business action, risk, wording and structured checks before reservation, using the route's native action mapping.

## Impact Analysis

The v3 main Packet still binds one case and branch. A multi-case Chrome stage uses the documented standalone entry.

## Validation Evidence

Main-entry Python regressions verify legacy read dispatch and reject changed action, intent, postcondition and structured readback before producing a claim or reservation.

## Safety And Privacy

The regressions use local synthetic data. The candidate carries no account, credential, or private service data.

## Risks And Follow-up

Use the candidate-bound acceptance record for availability of host-provided browser tools.

## Follow-up against 427621702fea774620aa96f3599dd5c60a20b354

The main entry accepts an ordinary legacy step without an inline postcondition when the approved Chrome plan supplies its expectation and deterministic verification. It still checks any supplied postcondition and structured verification, intended action and risk before reserving a run. A controlled main-workflow regression covers a click followed by an assertion and verifies the saved handoff steps. The fixture uses synthetic local inputs.
