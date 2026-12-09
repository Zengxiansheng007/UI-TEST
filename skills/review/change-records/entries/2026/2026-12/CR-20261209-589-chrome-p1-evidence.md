# CR-20261209-589 - Review Chrome P1 evidence

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | review |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | [UI-TEST #89](https://github.com/Zengxiansheng007/UI-TEST/issues/89) |
| Baseline | `c2dcd4d687dc61ac67f559b87d03d3f816ef0f05` |
| Author | Codex |

## Summary

Read exact Chrome exploration step references in the existing P1 review.

## Context And Problem

Chrome needs the same P1 review handoff that the existing workflow uses for Midscene.

## Sections Changed

The review reader accepts the two exploration stages, checks supplied original hashes, and treats a failed Chrome control assertion as a conflict.

## Decision And Alternatives

Keep the comparator in Chrome and consume the shared exploration and review contracts.

## Impact Analysis

The explicit Chrome route can reuse supported P0 evidence. Existing Midscene execution remains the default.

## Validation Evidence

Run the Chrome P1 Node tests against the real package entry and the existing P1 review tests.

## Safety And Privacy

The approved request binds the input and scope. Only gaps and required arrivals may reach the already authorized browser round.

## Risks And Follow-up

The review dispatch of newly approved points remains tracked by #91.
