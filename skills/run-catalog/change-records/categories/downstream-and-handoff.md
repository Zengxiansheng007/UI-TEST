# downstream-and-handoff

## Purpose

Track run-catalog changes.

## Outline

- [CR-20261212-109 · Catalog lookup and replay](../entries/2026/2026-12/CR-20261212-109-catalog-replay.md)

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

### CR-20261212-109 - Catalog lookup and replay

- Section changed: downstream-and-handoff
- Before: The reader could omit missing evidence and could not reverse search an unbound Chrome plan.
- After: Preserve stage ID and attempt identity, return local dates and report missing evidence for real attempts.
- Why: UI-TEST #109 requires the same historical identity in new sessions and reconstructed catalogs.
- Impact: Retains stage identifiers and reads original artifacts for verification.
- Validation: See local #109 focused tests, runtime receipts and isolated rebuild.
- Detail record: [CR-20261212-109 · Catalog lookup and replay](../entries/2026/2026-12/CR-20261212-109-catalog-replay.md)
