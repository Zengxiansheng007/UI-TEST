# CR-20261213-406 - Coverage and recovery

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff / core-skill-md / references-and-assets |
| Source | UI-TEST #114 T06 (N02, N03, N07, N10) |
| Baseline | aec008c |
| Author | Codex |
| Related Records | CR-20261212-403, CR-20261213-407 |

## Summary

Keep visual, source value, monitoring and recovery evidence separate.

## Context And Problem

Correct DOM text can be invisible. An unavailable channel cannot prove absence of errors.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md, references/p0-runtime.md, scripts/chrome_page.cjs, chrome_step.cjs, feedback.cjs, feedback.py, step_actions.cjs, navigation.py, presentation.cjs, presentation.py, publish.py, write_chain.py, tests/read_fixture.cjs, test_coverage.py and native_dialog.test.cjs | Chrome evidence | Preserve scoped facts and distinguish critical failures from auxiliary gaps. |

## Decision And Alternatives

Reuse the bound observer and daily report. No new executor, network probe or write.

## Detailed Change

Expose the approved readability check, source and selection separately. Preserve the first navigation failure and actual recovery. Record document scope and image timing.

## Impact Analysis

Existing plans retain the historical assertion shape. Extra source fields are opt-in. New unobserved surfaces can prevent passing an explicit no-error check.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Controlled behavior | pytest test_coverage.py | 8 passed after red checks | T06 red1-3 and green1-3 |
| Integration | node --test native_dialog.test.cjs | Remove surface listeners immediately on a native stop while preserving the passive dialog observer | T06 red4 and green5 |
| Package | validate_create_skill.py --require-change-records and sensitive scan | Tracked with candidate | T06 package and sensitive logs |

## Safety And Privacy

Approved synthetic local data only. No new write, model, attribution or installation permissions.

## Risks And Follow-up

Geometry alone cannot establish contrast or every painted effect. Compare original images and independent application timestamps. See ticket evidence for real browser limits.

Refs: UI-TEST #114 T06.
