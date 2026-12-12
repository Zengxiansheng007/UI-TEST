# CR-20261212-099 - Distinguish scoped icons and canvas targets

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | core-skill-md, references-and-assets, safety-and-governance, scripts-and-validation, downstream-and-handoff |
| Source | [UI-TEST #99](https://github.com/Zengxiansheng007/UI-TEST/issues/99) |
| Baseline | 6b035286eaea63f95293fa81e059c4aa8d95dceb |
| Author | Codex |
| Related Records | CR-20261212-096, CR-20261212-098 |

## Summary

Identify an unnamed icon in its business area and keep its UID. Gate canvas dispatch on explicit authority and independently checked context.

## Context And Problem

The original point conversion could not establish visual ownership and omitted the observed viewport and host inventory.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md and references/p0-runtime.md | Visual actions | Plan, evidence and failure examples |
| scripts/chrome_page.cjs, scripts/chrome_step.cjs, scripts/visual_target.cjs | Bound checks | Scoped node and canvas ownership, same-page recheck |
| scripts/publish.py | Preparation and publication | Validate and retain visual evidence |
| tests/chrome_step.test.cjs, tests/visual_target.test.cjs, tests/test_visual_target.py | Public contracts | Scoped icons, zero-click stops, receipt validation |

## Decision And Alternatives

Check the visible region before interpreting a point. Reuse the existing screenshot, binding and observer. A failed UID check cannot authorize a coordinate click.

## Detailed Change

Inspect only the approved original, require a single confirmed match, and recheck the viewport and prior state at dispatch. Use the fresh snapshot button UID where available. Keep actual tool and receipt references.

## Impact Analysis

Both Chrome entries use the same adapter. Earlier recorded evidence remains readable. New visual plans need business scope, and coordinates need an explicit grant. Other click and selection paths keep their original semantics.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Adapter | node --test skills/explore-chrome/tests/*.test.cjs | 55 passed, then 10 affected checks passed after repair | Scope and stop regressions |
| Publisher | python -B -m pytest skills/explore-chrome/tests | 17 passed | Preparation and publication |
| CLI | runtime-verify with the actual prepare entry | Passed | Preserved one scoped icon and refused two clicks |
| Package | create-skill validator and local sensitive data scan | Passed | No findings on the changed files |
| Forward task | Refresh Inbox once, then inspect the green point in Palette | Separate browser trial by integration owner | Controlled tests cannot establish real dispatch |

## Safety And Privacy

Only local synthetic inputs. No tool installation, fallback actor, hidden DOM export, external model or extra request. Local checks describe a candidate only.

## Risks And Follow-up

Actual official click_at success remains unverified on a host without that tool. The inspector and MCP dispatch are separate calls. After a possible dispatch only reconcile. Host promotion is separate.

## Nested region review repair after aef5d0c

An image alt attribute can name the parent button in the accessibility tree. The initial snapshot reader could skip that button and choose an anonymous child-region button instead. The bound document inspector already used the nearest region. Align the snapshot reader with that ownership rule and reject an unexpected named button in the selected region.

The controlled regression at the public step entry reproduced a Drafts UID being used in Inbox. Check both zero dispatch for conflicting names and a single direct Inbox UID after exiting Drafts. The local Chrome owner verifies browser behavior separately.

Refs: UI-TEST #94 C02, C09 and C16.
