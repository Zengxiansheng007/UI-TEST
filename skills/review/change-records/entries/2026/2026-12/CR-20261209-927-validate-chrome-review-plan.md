# CR-20261209-927 - Validate Chrome proposals before the attempt claim

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | review |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | [UI-TEST #84](https://github.com/Zengxiansheng007/UI-TEST/issues/84) integration review |
| Baseline | `1b9175ed4a3c87d8889037f2d737c8eda9a45ea6` |
| Author | Codex |

## Summary

Run the selected Chrome publisher's exact plan validator before freezing a proposal and again before writing an approved attempt claim.

## Context And Problem

The review entry accepted an empty verify object and deferred exact plan validation until after writing a claim.

## Sections Changed

| File | Change |
|---|---|
| scripts/p1_review.cjs | Reuse Chrome's check-plan command for proposed and approved plan bytes. |

## Decision And Alternatives

Call the publisher's validator from proposal review and approval before writing a claim. The existing review lock still coordinates concurrent attempts.

## Impact Analysis

An invalid old proposal cannot produce a newly claimed attempt when re-opened. The check is local and makes no browser calls.

## Validation Evidence

The P1 review regressions verify that an empty check creates no proposal or claim and an approved valid step cannot be dispatched twice.

## Safety And Privacy

The regressions use local synthetic data. The candidate carries no account, credential, or private service data.

## Risks And Follow-up

Use the candidate-bound acceptance record for availability of host-provided browser tools.
