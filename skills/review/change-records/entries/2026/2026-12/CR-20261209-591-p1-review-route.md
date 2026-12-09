# CR-20261209-591 - P1 review dispatches the approved point on its own route

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | review |
| Change Type | changed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff, safety-and-governance |
| Source | [UI-TEST #91](https://github.com/Zengxiansheng007/UI-TEST/issues/91) |
| Baseline | `566110c777be2ab220935d0854d12172f23edb0b` |
| Author | Codex |

## Summary

Read a delivered P1 handoff from the selected suite and continue on that round's route.

## Context And Problem

The existing review handled Chrome references but sent any approved follow-up to the Midscene stage.

## Sections Changed

The selected-suite command opens the shared review. Each Chrome approval yields one native plan from the existing claim journal and takes the original published delivery back. Midscene uses its original stage interface.

## Decision And Alternatives

Use the official Chrome child with the same preparation, same-tab readback and publication contracts used during exploration. Canonical observations bind the point to the plan and attempt.

## Impact Analysis

Independent exploration still returns its handoff. The main Skill continues review and controls further business stages. The journal preserves decisions, changed text and unresolved observations.

## Validation Evidence

The P1 review suite reported eight passes and the selected workflow suite reported one pass. Both Skill package checks had zero findings. The main command opened both original mixed handoffs and the reference-only handoff. A controlled approval invoked one official Chrome fill with independent same-tab readback and an original screenshot; the deferred action and both reopen checks made zero browser actions.

## Safety And Privacy

Reopening a claim never supplies a new dispatch. Keep unknown outcomes visible and retain the original archive.

## Risks And Follow-up

The Chrome publisher and host must deliver their original receipts. Continue to inspect a claim that has no verifiable result.
