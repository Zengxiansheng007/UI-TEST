# downstream-and-handoff

## Purpose

Record changes to downstream-and-handoff.

## Outline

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
