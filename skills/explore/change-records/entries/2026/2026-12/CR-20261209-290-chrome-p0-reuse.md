# CR-20261209-290 - Verified Chrome P0 reuse

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | [UI-TEST #90](https://github.com/Zengxiansheng007/UI-TEST/issues/90) |
| Baseline | `c2dcd4d687dc61ac67f559b87d03d3f816ef0f05` |
| Author | Codex |
| Related Records | CR-20261209-185 |

## Summary

Midscene P1 can reference a qualified Chrome P0 step. Covered steps keep the original evidence path, while gaps use the existing selected-exploration path.

## Context And Problem

The existing classifier accepts Midscene P0 originals and its own action signatures. Chrome P0 records an approved plan, MCP attribution and an independent Playwright result.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| p1_exploration.cjs | P0 classification | Read the selected attempt and dispatch its evidence check by route. |
| chrome_p0.cjs | Chrome proof | Check source plan bytes, condition, business object, action, independent readback and original image. |
| p1-exploration.md | Cross-route proof | Document the fields and fail-closed evidence boundary. |

## Decision And Alternatives

Each route keeps its own classifier. The existing P1 review handoff records the same source and current step identities.

## Impact Analysis

Existing Midscene attempts keep their current reader and rule set. An accepted Chrome reference is available before any new browser use. Actions without equivalent structured Chrome proof remain gaps.

## Validation Evidence

- [Controlled classifier tests](../../../../tests/chrome_p0_reuse.test.cjs) exercise fill-to-aiInput parity, zero effects, a different field, missing image, revised condition and modified plan.
- The local Chrome P0 fixture was read by the real P1 entry and delivered a reference-only handoff with zero new actions, runs or reports.
- Existing P1 tests exercise Midscene compatibility and execution boundaries. Actual model-side gap execution requires the applicable run approval.

## Safety And Privacy

The archive check reads only the plan and image bound to the selected attempt. All added test data is synthetic. No model credentials are written to code, plans or receipts.

## Risks And Follow-up

Older Chrome attempts can lack scoped business fields. Retain these as insufficient evidence. Exercise Midscene gap execution and review integration on the selected acceptance candidate before closing #90.
