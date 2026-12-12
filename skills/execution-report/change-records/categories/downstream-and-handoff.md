# downstream-and-handoff

## Purpose

Record changes to downstream-and-handoff.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-101 | Chrome progress and failed expectations | changed | Show completion independently of final passes and preserve each attempt and difference in the offline report. | applied |

- CR-20261207-101 · Exploration evidence

## Detailed Records

### CR-20261212-101 - Chrome progress and failed expectations

- Section changed · downstream-and-handoff
- Before · A failed intermediate expectation prevented delivery of later checks.
- After · Show completion independently of final passes and preserve each attempt and difference in the offline report.
- Why · UI-TEST #114 T01 requires independent progress and result evidence.
- Impact · The Chrome case maintains its existing formal review boundary.
- Validation · Controlled adapter, publication and report regressions.
- Detail record · [Chrome progress and failed expectations](../entries/2026/2026-12/CR-20261212-101-chrome-read-progress.md)

### CR-20261209-285 - Chrome stage report

- The common exploration publisher reads Chrome and historical Midscene originals, publishes the step index and produces one report per run. Chrome entries expose the source plan and tab-bound step attributions.
- [Detail record](../entries/2026/2026-12/CR-20261209-285-chrome-stage-report.md)

- [CR-20261207-101](../entries/2026/2026-12/CR-20261207-101-web-exploration.md) · Display each actor, first blockage, takeover and subsequent read in the existing offline stage report.
