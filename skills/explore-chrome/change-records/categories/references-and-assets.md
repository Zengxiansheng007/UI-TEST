# references and assets Change Ledger

## Purpose

Track references and assets changes in `explore-chrome`.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-101 | Guarded read-only checks | changed | Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof. | applied |

| Date | Change ID | Section | Change Type | Summary | Status |
| --- | --- | --- | --- | --- | --- |
| 2026-12-09 | CR-20261209-089 | P1 reference | changed | Add the independent Chrome P1 runtime and review handoff instructions. | applied |
| 2026-12-09 | CR-20261209-087 | Runtime reference | changed | Document the local bridge API and eligible screenshot evidence. | applied |

## Detailed Records

### CR-20261212-101 - Guarded read-only checks

- Section changed · references-and-assets
- Before · A failed intermediate expectation prevented delivery of later checks.
- After · Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof.
- Why · UI-TEST #114 T01 requires independent progress and result evidence.
- Impact · The Chrome case maintains its existing formal review boundary.
- Validation · Controlled adapter, publication and report regressions.
- Detail record · [Guarded read-only checks](../entries/2026/2026-12/CR-20261212-101-chrome-read-progress.md)

- [CR-20261209-925 · Chrome P0 screenshot and P1 page identity contracts](../entries/2026/2026-12/CR-20261209-925-chrome-archive-and-binding.md)

- [CR-20261209-089 · Offline P1 evidence comparison](../entries/2026/2026-12/CR-20261209-089-chrome-p1.md)

### CR-20261209-087 - Live page evidence

- Section changed: Runtime reference
- Before: The P0 client prepared UID actions and collected observations outside the step helper.
- After: Document the local bridge API and eligible screenshot evidence.
- Why: Issue #87 requires same-page, step-bound evidence and explicit stopped states.
- Impact: The optional step adapter provides normalized evidence to the current Chrome host.
- Validation: See the [detail record](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).
- Detail record: [Live page evidence](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).
