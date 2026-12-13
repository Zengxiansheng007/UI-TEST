# CR-20261212-403 - Chrome transient feedback

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, safety-and-governance, downstream-and-handoff, references-and-assets |
| Source | UI-TEST #114 T03, N01–N04 and N10 |
| Baseline | 4d84ab53b52716e63b8a136080141780926a875c |
| Author | Codex |
| Related Records | CR-20261212-101, CR-20261212-102 |

## Summary

Observe transient web feedback and classify independently of the business status.

## Context And Problem

Correct final data could conceal a transient error. A tester needs the observed sequence and independent outcome of each expectation.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md, references/p0-runtime.md, scripts/chrome_page.cjs, scripts/chrome_step.cjs, scripts/feedback.cjs, scripts/publish.py, scripts/feedback.py, tests/feedback.test.cjs, tests/test_feedback.py | Chrome step feedback | Observe transient web feedback and classify independently of the business status. |

## Decision And Alternatives

Use the original document binding, action window and immutable observations. A fixed wait or a second submission could change the product state and cannot recover the earlier evidence.

## Detailed Change

The observation preserves the baseline and visible transitions. Publication checks the original plan and chronology. A verified earlier action can receive a late observation without changing its expired assertion. Each finding has a stable identity and a separate effect on passing. The report shows timing, image limitations, source and pending or failed checks.

Review after 9a40f0d identified a default status-region false positive. Restrict the annotation to the final visible node identity and independently verified selector and value. Keep other nodes and earlier unexpected values for review. The controlled fixture emits only one JSON document when invoked by Python.

## Impact Analysis

No new Skill, dependency, network action, dispatch allowance, default route or formal eligibility. Historical observations have no inferred monitoring result.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Controlled DOM | node --test skills/explore-chrome/tests/feedback.test.cjs | Changed text and removal observed without hidden text | feedback.test.cjs |
| Publication | python -m pytest skills/explore-chrome/tests/test_feedback.py | 9 passed with controlled receipts | Business success, parallel outcomes, late source, tampering, gap and reissue |
| Skill | validate_create_skill.py --require-change-records | Local checks recorded in T03 work log | explore-chrome |
| Sensitive data | Review changed lines and scan candidate | Local synthetic data only | Controlled fixtures |

## Safety And Privacy

Only approved notice text is eligible. Hidden copies retain visibility evidence only. A later screenshot cannot certify a vanished notice. No live production access, external model, installation or host promotion.

## Risks And Follow-up

The integration owner checks the two live Chrome entry points independently. Forward test request — query the approved synthetic task once and read its detail, then provide the report and the observed changes. Controlled tests do not establish live page behavior.
