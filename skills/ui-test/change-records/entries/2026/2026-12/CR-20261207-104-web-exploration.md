# CR-20261207-104 · Web exploration routing

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | core-skill-md, downstream-and-handoff, references-and-assets, safety-and-governance, scripts-and-validation |
| Source | UI-TEST #76 |
| Baseline | 1364122 |
| Author | Codex |

## Summary

Route P0 to runExplorationStage, completed P1 to runP1Exploration and its handoff to reviewP1. Formal Playwright regression remains separate.

## Context And Problem

A script could operate a control while a model read a separate crop. The historical outcome and its actor must remain distinguishable in a new exploration.

## Sections Changed

| Resource | Change |
|---|---|
| `skills/ui-test/SKILL.md` | Updated |
| `skills/ui-test/assets/source-baseline.json` | Updated |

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
