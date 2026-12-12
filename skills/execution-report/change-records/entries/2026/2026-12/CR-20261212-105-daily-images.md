# CR-20261212-105 - Daily stage screenshots

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #105 under #95, R03–R08 |
| Baseline | c4596b3b999816f4b59fe31736a405693eabd9e4 |
| Author | Codex |

## Summary

Use relative, digest-checked original screenshots in daily reports.

## Context And Problem

Embedding all screenshots enlarged ordinary reports. Retiring a temporary source could invalidate a direct file reference.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | Offline review | Distinguish daily stage evidence from historical standalone diagnostics |
| scripts/daily_images.py, image_viewer.py, observations.py, stage_report.py, session_report.py, generate_report.py and tests/test_daily_images.py | Reading and verification | Resolve local references independently from original provenance |

## Decision And Alternatives

Reuse durable images in the owning stage. Preserve temporary, early-expiring, cross-volume, external or approved embedded pixels within the delivery before rendering. Explicit standalone diagnostics keep their prior contract.

## Detailed Change

The stage publishes a relative URL for each available screenshot, including alternate captures in the source index. Metadata and the viewer use that same address. The machine index retains capture identity and source. Match screenshots to attempts before selecting each state's representative.

## Impact Analysis

The selected execution-report package owns rendering for both exploration routes and Playwright. The ui-test-execution-report compatibility validator recognizes the daily marker. The underlying observations and V5 stay read-only.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| CLI | ui_test_suite.py execution-report | Valid observation delivered, altered image rejected | #105 runtime-3acc7b/qualification/result.json |
| Local Chrome | Offline fixture with retired sources | Verified 11 images, zoom, focus and full-page dimensions | #105 offline-3795b5/result.json |
| Formal reader | Rebuild two copied public47 sessions | Verified 5 images against the original evidence | #105 historical-3bd796/result.json |
| Regression | pytest on both report packages and affected stage tests | 68 passed and one skipped on the default Python path. The isolated duplicate-worker test passed with the existing xdist package added to the test process path. Final focused run including relative receipt and nested metadata passed 27 tests. | #105 pytest.log, xdist.log and final-regression.log |
| Skill validation | validate_create_skill.py --require-change-records and compatibility validator | No P0/P1 findings | #105 package validation logs and validator-legacy.json |

## Safety And Privacy

Synthetic data and isolated copies only. The changed-file scan found no credential values. Existing sensitive-field and digest checks remain in effect. No business calls, publishing, or installation.

## Risks And Follow-up

Keep stage assets available alongside the daily report. Separate portable export, module placement and retention follow their own tickets. Package checks establish local candidate behavior only.
