# scripts-and-validation

## Purpose

Track changes to scripts-and-validation.

## Outline

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- [CR-20261127-076 · Formal write budget](../entries/2026/2026-11/CR-20261127-076-formal-budget.md)

## Detailed Records

### CR-20261127-076 · Scoped formal write permits

The approved node and phase limit restricts protected writes before the click. See the [change and controlled regression evidence](../entries/2026/2026-11/CR-20261127-076-formal-budget.md).

The controller regression also reopens the failed batch, checks that no additional node ran, and reads the original denial from the formal report.

CR-20261127-076 also covers a denied reservation followed by an interrupted worker in the same serial report.

### CR-20261212-106 - Module reports

- Section changed: scripts-and-validation
- Before: Consumers assumed a stage-local report.html.
- After: Return the same stage URL for dispatch, interruption and standalone session delivery. Keep the interrupted batch and the unstarted rows together.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)
