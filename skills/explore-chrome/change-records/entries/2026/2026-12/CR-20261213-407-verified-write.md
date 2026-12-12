# CR-20261213-407 - Verified writes

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / safety-and-governance / scripts-and-validation / downstream-and-handoff |
| Source | UI-TEST #114 T07, N04 through N09 |
| Baseline | 48974aa |
| Author | Codex |
| Related Records | CR-20261212-403, CR-20261212-404 |

## Summary

Record independent display and business results. Recheck each authorized operation on the bound document.

## Context And Problem

An accepted click alone cannot establish current prerequisites. A rollback or changed audience can invalidate the next operation.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md, references/p0-runtime.md | Consecutive writes | Declare visible fields and separate allowances. |
| scripts/chrome_step.cjs, scripts/chrome_page.cjs, scripts/step_actions.cjs, scripts/write_chain.cjs | Execution | Verify fields and history around each named operation. |
| scripts/publish.py, scripts/write_chain.py | Delivery | Compare original plan with action, current prerequisites and effect. |
| tests/chain_sample.cjs, tests/write_chain.test.cjs, tests/test_write_chain.py | Controlled scenarios | Verify stops, budget, failure retention and HTML. |

## Decision And Alternatives

Use the existing reservation, same-page binding and passive network observer. No second executor or request.

## Detailed Change

Require a single originally authorized click per distinct action. Preserve each independent acceptance. A change after the initial read affects the next decision, never the previous assertion.

## Impact Analysis

Single unguarded writes and legacy read cases retain their own behavior. Multiple writes in new plans need guard evidence. Require fixed identity and operation-specific records. Do not infer delivery from acceptance.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Adapter | node --test write_chain.test.cjs | Failed before checks and passed after | T07 red1, red2, green1 and green2 logs |
| Publication | pytest test_write_chain.py | Ten controlled tests passed after ten failures | T07 red3 and green3 logs |
| Package review | validate_create_skill.py --require-change-records and sensitive scan | Candidate validation tracked in the ticket | T07 validation logs |

## Safety And Privacy

Use only approved, redacted local evidence. Reuse existing natural requests. No model, installation, external business or global configuration change.

## Risks And Follow-up

An adapter is not a host enforcement boundary. A visible field check and a browser click are separate calls. Stop where continued validity cannot be established. The isolated real-browser comparison is tracked separately.

Refs: UI-TEST #114 T07.
