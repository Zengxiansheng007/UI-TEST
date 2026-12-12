# Scripts and validation

## Purpose

Track changes to the published run catalog and query behavior.

## Outline

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- CR-20261209-288 · 双路线探索目录

## Detailed Records

- [CR-20261209-288 · 双路线探索目录](../entries/2026/2026-12/CR-20261209-288-dual-exploration-catalog.md)

### CR-20261212-106 - Module reports

- Section changed: scripts-and-validation
- Before: Consumers assumed a stage-local report.html.
- After: Register the relative report path and owner with the stage. Resolve origin from the execution summary folder.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)
