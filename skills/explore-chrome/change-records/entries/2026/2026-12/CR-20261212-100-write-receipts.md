# CR-20261212-100 - Object-bound write receipts

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff / core-skill-md / references-and-assets |
| Source | UI-TEST #100 C19 and C20 |
| Baseline | 6b03528 |
| Author | Codex |
| Related Records | CR-20261212-097 |

## Summary

Separate explicit acceptance, refusal, final results, feedback and uncertain dispatch.

## Context And Problem

The generic plan required a page assertion and checked only request identity. A mismatched response could wrongly satisfy a business check.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md and references/p0-runtime.md | Write checks | Declare the approved level and stopping rules |
| scripts/chrome_step.cjs, scripts/write_result.cjs | Dispatch | Compare page and receipt independently |
| scripts/publish.py | Validation | Check plan, evidence and status before publishing |
| tests/write_sample.cjs, tests/write_receipt.test.cjs, tests/test_write_result.py | Controlled samples | Exercise dispatch and publication |

## Decision And Alternatives

Reuse the scoped passive listener. An approved write adds response identity and business semantics. Existing query observations retain their original contract.

## Detailed Change

Require the same object on both sides of the exchange. Preserve the original page reading independently. A rejection can satisfy a negative case. Unknown dispatch stops dependent actions. Report recovery reuses prior evidence.

## Impact Analysis

The Chrome caller opts in through verify.write. Receipt-only acceptance requires case approval. Existing plans keep their original UI checks.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Simulated dispatch | node --test skills/explore-chrome/tests/write_receipt.test.cjs | Controlled coverage | #100 green-boundaries.log |
| Publication | pytest skills/explore-chrome/tests/test_write_result.py | See ticket evidence | #100 green-publish.log |
| Candidate | validate_create_skill.py --require-change-records and sensitive scan | See local review | #100 validation.log |

## Safety And Privacy

Only selected business fields enter the evidence. No request interception, replay, new model call, installation or delivery permission.

## Risks And Follow-up

Synthetic event tests cannot establish actual host behavior. Keep the serial browser trial and independent review separate.

Refs: UI-TEST #94, #100.

## Non-boolean receipt review

At e39a21c a string, number or null for accepted stopped publication after one dispatch. Preserve the original scalar and mark the interface insufficient. The controlled submit to recorded_step checks include all three values and the boolean controls. All 12 publication tests passed. See #100 green-nonboolean.log. No browser action or retry is needed.

## Fresh refusal and late UI timeout

Baseline 07dc770 could lose a new, explicitly identified refusal on a subsequent read timeout. Treat the exact approved refusal as terminal evidence only after a change from baseline. Preserve its mismatch with the expected state while the passive response window finishes. Both receipt policies now report a conflict on contradictory acceptance. An unchanged old refusal continues waiting. See #100 red-refusal.log, green-refusal.log and green-refusal-node.log. The original live trace remains untouched. No browser actions in this repair.
