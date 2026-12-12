# downstream-and-handoff

## Purpose

Record changes to downstream-and-handoff.

## Outline

- 2026-12-12 · CR-20261212-098 · Bind a button to the current business row · applied

- 2026-12-12 · CR-20261212-096 · Native selection by heading · applied

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-097 | downstream-and-handoff | fixed | Frame-bound Chrome readback | applied |

- CR-20261209-089 · Offline P1 evidence comparison

## Detailed Records

### CR-20261212-097 - Frame-bound Chrome readback

- Section changed: downstream-and-handoff
- Before: Top-level locators and snapshot matching could not isolate an embedded business document.
- After: Bind the approved frame across the MCP snapshot, Playwright readback and natural response. Validate the evidence at publication.
- Why: UI-TEST #97, C05 and C18.
- Impact: Same-page observations in Chrome and the shared Midscene callback.
- Validation: Offline adapter, observer and receipt regressions. Host acceptance is tracked separately.
- Detail record: [Frame-bound Chrome readback](../entries/2026/2026-12/CR-20261212-097-same-page-readback.md)


- [CR-20261209-925 · Chrome P1 archived business page and step references](../entries/2026/2026-12/CR-20261209-925-chrome-archive-and-binding.md)

- [CR-20261209-089](../entries/2026/2026-12/CR-20261209-089-chrome-p1.md)


### CR-20261212-096 - Native selection by heading

- Section changed: downstream-and-handoff
- Before: Plans required a technical target and missing field labels blocked value-only evidence.
- After: Match a unique visible native dropdown under the approved heading and retain separate selection and label evidence.
- Why: UI-TEST #96, C01 and C15.
- Impact: Both Chrome entries use one approved plan per actual run. Existing fill plans keep their original checks.
- Validation: Local synthetic checks and separate browser verification recorded by the integration owner.
- Detail record: [CR-20261212-096](../entries/2026/2026-12/CR-20261212-096-native-selection.md)

### CR-20261212-098 - Bind a button to the current business row

- Section changed: downstream-and-handoff
- Before: Technical targeting could not disambiguate same-name actions from a current business record.
- After: Match the visible identity, current ownership and fresh snapshot before dispatch. Keep exclusions.
- Why: UI-TEST #98, C14 and C17.
- Impact: Both entry paths share the original plan and delivery contract. No browser or host permissions added.
- Validation: Local controlled regressions. Official Chrome trial recorded separately by the integration owner.
- Detail record: [CR-20261212-098](../entries/2026/2026-12/CR-20261212-098-row-action.md)

### CR-20261212-201 - Parent actions

- Section changed: downstream-and-handoff
- Before: One receipt did not explain the scope and sequence of a lookup and an entry click.
- After: Preserve independent readback, one-use action claims and the dialog stop under the original parents.
- Why: UI-TEST #101, C13.
- Impact: The main handoff and independent plan share this adapter and receipt.
- Validation: Local synthetic checks. Browser results are tracked by the integration owner.
- Detail record: [CR-20261212-201](../entries/2026/2026-12/CR-20261212-201-parent-actions.md)
