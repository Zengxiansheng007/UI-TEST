# downstream-and-handoff

## Purpose

Track run-catalog changes.

## Outline

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

## Detailed Records

### CR-20261212-106 - Module reports

- Section changed: downstream-and-handoff
- Before: Consumers assumed a stage-local report.html.
- After: Register the relative report path and owner with the stage. Resolve origin from the execution summary folder.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)
