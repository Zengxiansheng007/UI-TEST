# CR-20261209-489 - Chrome P1 selected route

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | core-skill-md, downstream-and-handoff |
| Source | [UI-TEST #89](https://github.com/Zengxiansheng007/UI-TEST/issues/89) |
| Baseline | `c2dcd4d687dc61ac67f559b87d03d3f816ef0f05` |
| Author | Codex |

## Summary

Use the current round's selected executor for a complete P1 draft.

## Context And Problem

Chrome needs the same P1 review handoff that the existing workflow uses for Midscene.

## Sections Changed

The main Skill sends an explicit Chrome round to the Chrome package's own P1 runtime and passes the handoff to review.

## Decision And Alternatives

Keep the comparator in Chrome and consume the shared exploration and review contracts.

## Impact Analysis

The explicit Chrome route can reuse supported P0 evidence. Existing Midscene execution remains the default.

## Validation Evidence

Run the Chrome P1 Node tests against the real package entry and the existing P1 review tests.

## Safety And Privacy

The approved request binds the input and scope. Only gaps and required arrivals may reach the already authorized browser round.

## Risks And Follow-up

The selected runtime must resolve the current local suite.
