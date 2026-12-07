# CR-20261207-102 · Midscene-led exploration

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | core-skill-md, downstream-and-handoff, references-and-assets, safety-and-governance, scripts-and-validation |
| Source | UI-TEST #76 |
| Baseline | 1364122 |
| Author | Codex |

## Summary

Bind actions to the selected page, verify both visible fields and naturally observed business responses, preserve fresh failure scenes, and explore only evidenced P1 gaps and their arrival steps.

## Context And Problem

A script could operate a control while a model read a separate crop. The historical outcome and its actor must remain distinguishable in a new exploration.

## Sections Changed

| Resource | Change |
|---|---|
| `skills/explore/SKILL.md` | Updated |
| `skills/explore/references/exploration-delivery.md` | Updated |
| `skills/explore/references/p1-exploration.md` | Added |
| `skills/explore/scripts/exploration_stage.cjs` | Updated |
| `skills/explore/scripts/p1_exploration.cjs` | Added |
| `skills/explore/scripts/page_actions.cjs` | Added |
| `skills/explore/scripts/stage_capture.cjs` | Updated |
| `skills/explore/scripts/step_observation.cjs` | Added |
| `skills/explore/scripts/step_takeover.cjs` | Added |
| `skills/explore/tests/page_actions.test.cjs` | Added |
| `skills/explore/tests/step_observation.test.cjs` | Added |
| `skills/explore/tests/takeover.test.cjs` | Added |
| `skills/explore/tests/takeover_browser.cjs` | Added |

## Decision And Alternatives

Use the existing exploration, evidence and report entries. A callback returning success by itself does not establish that a model issued a business action.

## Impact Analysis

Existing deterministic regression remains a separate workflow. New handoff data concerns the current exploration attempt and related P0 evidence.

## Validation Evidence

See the [integrated verification receipt](../../../../../../docs/validation/web-midscene-76.md). It distinguishes local browser execution, SDK transport and real model verification. This record does not grant installation or acceptance.

## Safety And Privacy

Only synthetic data is used in the demonstration. The selected model's business image is distinct from locally masked report images. No raw authorization headers belong in a receipt.

## Risks And Follow-up

A historical attempt cannot recover an image it never produced. Arbitrary user code remains outside the supported exploration dispatcher.
