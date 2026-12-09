# CR-20261209-926 - Chrome reference provenance

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | [UI-TEST #84](https://github.com/Zengxiansheng007/UI-TEST/issues/84) integration review |
| Baseline | `1b9175ed4a3c87d8889037f2d737c8eda9a45ea6` |
| Author | Codex |

## Summary

Require matching business input and natural response origin before adopting Chrome P0 facts. Qualify viewport steps when the prior state, mapped coordinates, original image digest and independent business readback agree.

## Context And Problem

The cross-route comparator ignored response origin and structured input, and required a snapshot UID for every click.

## Sections Changed

| File | Change |
|---|---|
| scripts/chrome_p0.cjs | Verify operation-specific target and image evidence and compare business data. |
| scripts/step_observation.cjs | Record the matched passive network origin in readback. |
| scripts/p1_exploration.cjs | Keep the selected business object and structured data in same-route comparisons. |
| references/p1-exploration.md | Explain the fields required for viewport and natural response references. |

## Decision And Alternatives

Check the action's own locator proof, retain exact data and origin, and validate screenshot and before-state provenance for coordinate clicks.

## Impact Analysis

Previously sealed references lacking required provenance remain visible as historical evidence and resolve to gaps during a new comparison.

## Validation Evidence

The Chrome P0 reuse regression exercises positive and missing-digest viewport cases and rejects alternate origins, changed data and missing origin evidence.

## Safety And Privacy

The regressions use local synthetic data. The candidate carries no account, credential, or private service data.

## Risks And Follow-up

Use the candidate-bound acceptance record for availability of host-provided browser tools.
