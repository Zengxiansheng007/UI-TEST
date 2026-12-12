# safety and governance Change Ledger

## Purpose

Track safety and governance changes in `explore-chrome`.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-101 | Guarded read-only checks | changed | Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof. | applied |

| Date | Change ID | Section | Change Type | Summary | Status |
| --- | --- | --- | --- | --- | --- |
| 2026-12-09 | CR-20261209-087 | Page data and action boundaries | changed | Keep unscoped snapshot text local, require viewport authorization, and stop after an unconfirmed effect. | applied |

## Detailed Records

### CR-20261212-101 - Guarded read-only checks

- Section changed · safety-and-governance
- Before · A failed intermediate expectation prevented delivery of later checks.
- After · Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof.
- Why · UI-TEST #114 T01 requires independent progress and result evidence.
- Impact · The Chrome case maintains its existing formal review boundary.
- Validation · Controlled adapter, publication and report regressions.
- Detail record · [Guarded read-only checks](../entries/2026/2026-12/CR-20261212-101-chrome-read-progress.md)

- [CR-20261209-925 · Chrome approved page and evidence capture scope](../entries/2026/2026-12/CR-20261209-925-chrome-archive-and-binding.md)

### CR-20261209-087 - Live page evidence

- Section changed: Page data and action boundaries
- Before: The P0 client prepared UID actions and collected observations outside the step helper.
- After: Keep unscoped snapshot text local, require viewport authorization, and stop after an unconfirmed effect.
- Why: Issue #87 requires same-page, step-bound evidence and explicit stopped states.
- Impact: The optional step adapter provides normalized evidence to the current Chrome host.
- Validation: See the [detail record](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).
- Detail record: [Live page evidence](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).
