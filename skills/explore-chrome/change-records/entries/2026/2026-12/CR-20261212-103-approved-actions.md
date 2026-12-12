# CR-20261212-103 - P1 approved actions

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff, safety-and-governance |
| Source | [UI-TEST #103](https://github.com/Zengxiansheng007/UI-TEST/issues/103) |
| Baseline | 91a5148dbdbdda30acc64edede9e107bfa199bb0 |
| Author | Codex |
| Related Records | CR-20261212-103 in explore, explore-chrome and review |

## Summary

Execute only approved gaps and necessary arrivals, preserving the full draft.

## Context And Problem

All gaps and prerequisites were implicitly selected.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/p1_exploration.cjs | P1 | Execute only approved gaps and necessary arrivals, preserving the full draft. |
| references/p1-runtime.md | Execution | Describe exact approval boundaries and compatibility. |

## Decision And Alternatives

Keep each comparator local. Exercise the same approval inputs through both entries and retain old review references.

## Detailed Change

Explicitly approve gaps and necessary arrivals. No answer or an empty answer yields review only. Retain previous and current attempts separately. Preserve the original budget for compound steps.

## Impact Analysis

Older delivered handoffs remain readable. New callers that execute gaps must provide approved IDs and their approval reference. Only the main workflow advances across stages.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Regression | node --test tests/p1_approval.test.cjs | See #103 receipt | Controlled samples for both routes and review |
| Forward check | Permit one new branch with a prior arrival, defer other gaps | See #103 receipt | Frozen local evidence and isolated samples |
| Skill validation | validate_create_skill.py --require-change-records | See #103 receipt | Candidate package check |

## Safety And Privacy

Synthetic examples only. Host verifies the actual approval. See #103 for sensitive-data scan results.

## Risks And Follow-up

No host promotion, global installation or external model test. Route-level execution and historical records are reported separately.

Refs: UI-TEST #94 C04, C10.
