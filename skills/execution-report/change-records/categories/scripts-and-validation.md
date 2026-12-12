# Scripts and validation

## Purpose

Track report reader behavior and its executable verification.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-101 | Chrome progress and failed expectations | changed | Show completion independently of final passes and preserve each attempt and difference in the offline report. | applied |

- CR-20261207-101 · Exploration evidence

The selected report owner reads recorded observations or V5 sessions independently.

## Detailed Records

### CR-20261212-101 - Chrome progress and failed expectations

- Section changed · scripts-and-validation
- Before · A failed intermediate expectation prevented delivery of later checks.
- After · Show completion independently of final passes and preserve each attempt and difference in the offline report.
- Why · UI-TEST #114 T01 requires independent progress and result evidence.
- Impact · The Chrome case maintains its existing formal review boundary.
- Validation · Controlled adapter, publication and report regressions.
- Detail record · [Chrome progress and failed expectations](../entries/2026/2026-12/CR-20261212-101-chrome-read-progress.md)

- [CR-20261209-288 · 双路线探索目录](../entries/2026/2026-12/CR-20261209-288-dual-exploration-catalog.md)

### CR-20261209-285 - Chrome stage report

- The common exploration publisher reads Chrome and historical Midscene originals, publishes the step index and produces one report per run. Chrome entries expose the source plan and tab-bound step attributions.
- [Detail record](../entries/2026/2026-12/CR-20261209-285-chrome-stage-report.md)

- [CR-20261207-101](../entries/2026/2026-12/CR-20261207-101-web-exploration.md) · Display each actor, first blockage, takeover and subsequent read in the existing offline stage report.

- [CR-20261127-079 · Offline batch report](../entries/2026/2026-11/CR-20261127-079-batch-reader.md)

- [CR-20261127-074 · Independent report reader](../entries/2026/2026-11/CR-20261127-074-offline-report.md)

- [CR-20261209-287 · Chrome step evidence](../entries/2026/2026-12/CR-20261209-287-chrome-step-evidence.md) · Show tool receipts, coordinates and each available assertion in the step report.
