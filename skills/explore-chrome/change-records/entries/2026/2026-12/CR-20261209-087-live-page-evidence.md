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

## Decision And Alternatives

Use the official endpoint's current tool list to choose a scoped snapshot when available. Keep the raw accessibility response local when a version only provides a page snapshot. Keep image pixels and CSS action coordinates separate.

## Impact Analysis

The existing P0 receipt and publication path remains available. The new coordinate receipt needs the Chrome publisher to recognize its evidence fields before complete report delivery.

## Validation Evidence

| Check | Command or Method | Result |
| --- | --- | --- |
| Step adapter and existing exploration stage | Node regression | 12 passed. |
| Existing Chrome workflow and coordinate report | Python regression | 4 passed. The coordinate test reproduced rejection by the unchanged publisher and is marked as expected failure. |
| Official Chrome DevTools MCP 1.15.0 | Isolated browser and loopback fixture | Passed same-URL tab isolation, refreshed UID, correct and wrong icon outcomes, absent target, absent coordinate capability, and a missing required response. |
| Single native request | Same real browser fixture | Separate page and network assertions passed. A trusted native submit and one server POST 201 had the same synthetic tab marker. |
| Skill packaging | create-skill validator with change records | No change-record finding. The P0 baseline SKILL.md has two missing section findings and one resource pointer finding. |

## Safety And Privacy

Use only confirmed scoped selectors, opt-in viewport capture, and official tool references. Preserve screenshots as local original bytes. Hold unscoped snapshot text outside model input. Unconfirmed write outcomes end the attempt.

## Risks And Follow-up

Stage report publication for coordinate steps is pending. The existing publisher currently rejects `click_at` and was outside the available write permission.
