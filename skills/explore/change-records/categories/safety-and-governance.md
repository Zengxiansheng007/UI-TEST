# safety-and-governance

## Purpose

Track safety-and-governance decisions for exploration.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-097 | safety-and-governance | fixed | Step-scoped passive observation | applied |

- CR-20261207-102 · Midscene-led exploration

- CR-20261127-075 · Case-scoped write pause.

## Detailed Records

### CR-20261212-097 - Step-scoped passive observation

- Section changed: safety-and-governance
- Before: Listeners stopped admitting new requests immediately after UI inspection.
- After: Keep one bounded request window, reject duplicate events and compare the approved UI baseline and current condition.
- Why: UI-TEST #97, C05 and C18.
- Impact: Same-page observations in Chrome and the shared Midscene callback.
- Validation: Offline adapter, observer and receipt regressions. Host acceptance is tracked separately.
- Detail record: [Step-scoped passive observation](../entries/2026/2026-12/CR-20261212-097-same-page-readback.md)


- [CR-20261209-926 · Chrome reference provenance](../entries/2026/2026-12/CR-20261209-926-chrome-reference-provenance.md)

### CR-20261209-290 - Verified Chrome P0 reuse

- Require an existing qualified original for cross-route reuse. Insufficient evidence remains a gap.
- [Detail record](../entries/2026/2026-12/CR-20261209-290-chrome-p0-reuse.md)

- [CR-20261207-102](../entries/2026/2026-12/CR-20261207-102-web-exploration.md) · Bind actions to the selected page, verify both visible fields and naturally observed business responses, preserve fresh failure scenes, and explore only evidenced P1 gaps and their arrival steps.

- [CR-20261127-075](../entries/2026/2026-11/CR-20261127-075-unknown-write.md) Explicit unknown captures respect scope and waiting cases have zero attempts.
