# CR-20261209-087 - Chrome live page evidence

| Field | Value |
| --- | --- |
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | references-and-assets, scripts-and-validation, safety-and-governance |
| Source | UI-TEST #87 |
| Baseline | c2dcd4d687dc61ac67f559b87d03d3f816ef0f05 |
| Author | Codex |
| Related Records | #85, #86 |

## Summary

Add a step adapter that binds an official Chrome DevTools MCP action, independent observations and original viewport evidence to one document.

## Context And Problem

A same-page P0 readback already existed. The step caller separately selected the UID, tracked the action and recovered screenshots.

## Sections Changed

| File | Section | Change Summary |
| --- | --- | --- |
| `references/p0-runtime.md` | Local Chrome step adapter | Describe the bridge and the authorization and publication boundaries. |
| `scripts/chrome_page.cjs` | Same-tab binding | Add scoped identity and precondition reads. |
| `scripts/chrome_step.cjs` | Official tool sequence | Select a fresh UID or a point in an approved viewport, verify the business result and save evidence. |
| `tests/chrome_step.test.cjs` | Step entry | Cover redraws, scaled coordinates and stopped runs. |
| `scripts/publish.py` and `tests/test_chrome_receipts.py` | Stage entry | Preserve coordinate and snapshot receipts, bind original before and failure images and retain the unexecuted suffix. |

## Decision And Alternatives

Use the official endpoint's current tool list to choose a scoped snapshot when available. Keep the raw accessibility response local when a version only provides a page snapshot. Keep image pixels and CSS action coordinates separate.

## Impact Analysis

The publisher accepts scoped snapshot and coordinate receipts alongside the earlier UID receipt format. The shared stage report displays actual Chrome action and verification fields.

## Validation Evidence

| Check | Command or Method | Result |
| --- | --- | --- |
| Step adapter and existing exploration stage | Node regression | 12 passed. |
| Existing Chrome workflow and coordinate report | Python regression | The publisher and selected-suite report regressions cover the new coordinates, original images, call references, failure and unexecuted suffix. |
| Official Chrome DevTools MCP 1.15.0 | Isolated browser and loopback fixture | Passed same-URL tab isolation, refreshed UID, correct and wrong icon outcomes, absent target, absent coordinate capability, and a missing required response. |
| Single native request | Earlier real browser fixture | Separate page and network assertions passed. A trusted native submit and one server POST 201 had the same synthetic tab marker. |
| Main workflow | Actual Chrome, loopback fixture, no submit | The positive result and intentional misclick each produced one report and returned the original observed or blocked stage. |
| Main workflow with missing response | Actual Chrome, read-only loopback attempt | The sealed report returned the control pass and missing required network evidence. The local command wrapper timed out after the report and completion receipt were written. No owned test processes remained. |
| Skill packaging | create-skill validator with change records | No change-record finding. The P0 baseline SKILL.md has two missing section findings and one resource pointer finding. |

## Safety And Privacy

Use only confirmed scoped selectors, opt-in viewport capture, and official tool references. Preserve screenshots as local original bytes. Hold unscoped snapshot text outside model input. Unconfirmed write outcomes end the attempt.

## Risks And Follow-up

The initial candidate's coordinate publication was rejected by the legacy publisher. The user then authorized the adapter change. Native response success uses the preserved single-submit original from the prior qualification. The main-stage retest did not submit the form.
