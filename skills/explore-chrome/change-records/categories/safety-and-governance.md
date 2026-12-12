# safety and governance Change Ledger

## Purpose

Track safety and governance changes in `explore-chrome`.

## Outline

- 2026-12-12 · CR-20261212-098 · Bind a button to the current business row · applied

- 2026-12-12 · CR-20261212-096 · Native selection by heading · applied

| Date | Change ID | Section | Change Type | Summary | Status |
| --- | --- | --- | --- | --- | --- |
| 2026-12-12 | CR-20261212-097 | safety-and-governance | fixed | Frame-bound Chrome readback | applied |
| 2026-12-09 | CR-20261209-087 | Page data and action boundaries | changed | Keep unscoped snapshot text local, require viewport authorization, and stop after an unconfirmed effect. | applied |

## Detailed Records

### CR-20261212-097 - Frame-bound Chrome readback

- Section changed: safety-and-governance
- Before: Top-level locators and snapshot matching could not isolate an embedded business document.
- After: Bind the approved frame across the MCP snapshot, Playwright readback and natural response. Validate the evidence at publication.
- Why: UI-TEST #97, C05 and C18.
- Impact: Same-page observations in Chrome and the shared Midscene callback.
- Validation: Offline adapter, observer and receipt regressions. Host acceptance is tracked separately.
- Detail record: [Frame-bound Chrome readback](../entries/2026/2026-12/CR-20261212-097-same-page-readback.md)


- [CR-20261209-925 · Chrome approved page and evidence capture scope](../entries/2026/2026-12/CR-20261209-925-chrome-archive-and-binding.md)

### CR-20261209-087 - Live page evidence

- Section changed: Page data and action boundaries
- Before: The P0 client prepared UID actions and collected observations outside the step helper.
- After: Keep unscoped snapshot text local, require viewport authorization, and stop after an unconfirmed effect.
- Why: Issue #87 requires same-page, step-bound evidence and explicit stopped states.
- Impact: The optional step adapter provides normalized evidence to the current Chrome host.
- Validation: See the [detail record](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).
- Detail record: [Live page evidence](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).


### CR-20261212-096 - Native selection by heading

- Section changed: safety-and-governance
- Before: Plans required a technical target and missing field labels blocked value-only evidence.
- After: Match a unique visible native dropdown under the approved heading and retain separate selection and label evidence.
- Why: UI-TEST #96, C01 and C15.
- Impact: Both Chrome entries use one approved plan per actual run. Existing fill plans keep their original checks.
- Validation: Local synthetic checks and separate browser verification recorded by the integration owner.
- Detail record: [CR-20261212-096](../entries/2026/2026-12/CR-20261212-096-native-selection.md)

- [CR-20261212-097 · C05 review repair](../entries/2026/2026-12/CR-20261212-097-same-page-readback.md#c05-review-repair-after-d4c9fe6) verifies the live child and snapshot document before UID dispatch.

### CR-20261212-098 - Bind a button to the current business row

- Section changed: safety-and-governance
- Before: Technical targeting could not disambiguate same-name actions from a current business record.
- After: Match the visible identity, current ownership and fresh snapshot before dispatch. Keep exclusions.
- Why: UI-TEST #98, C14 and C17.
- Impact: Both entry paths share the original plan and delivery contract. No browser or host permissions added.
- Validation: Local controlled regressions. Official Chrome trial recorded separately by the integration owner.
- Detail record: [CR-20261212-098](../entries/2026/2026-12/CR-20261212-098-row-action.md)

### CR-20261212-201 - Parent actions

- Section changed: safety-and-governance
- Before: One receipt did not explain the scope and sequence of a lookup and an entry click.
- After: Preserve independent readback, one-use action claims and the dialog stop under the original parents.
- Why: UI-TEST #101, C13.
- Impact: The main handoff and independent plan share this adapter and receipt.
- Validation: Local synthetic checks. Browser results are tracked by the integration owner.
- Detail record: [CR-20261212-201](../entries/2026/2026-12/CR-20261212-201-parent-actions.md)
