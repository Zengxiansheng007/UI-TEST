# downstream-and-handoff

## Purpose

Record changes to downstream-and-handoff.

## Outline

- [CR-20261212-105 · Daily stage screenshots](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

- CR-20261207-101 · Exploration evidence

## Detailed Records

### CR-20261209-285 - Chrome stage report

- The common exploration publisher reads Chrome and historical Midscene originals, publishes the step index and produces one report per run. Chrome entries expose the source plan and tab-bound step attributions.
- [Detail record](../entries/2026/2026-12/CR-20261209-285-chrome-stage-report.md)

- [CR-20261207-101](../entries/2026/2026-12/CR-20261207-101-web-exploration.md) · Display each actor, first blockage, takeover and subsequent read in the existing offline stage report.

### CR-20261212-105 - Daily stage screenshots

- Section changed: downstream-and-handoff
- Before: Daily reports relied on embedded screenshot bytes.
- After: Verified originals are addressed relative to the daily report.
- Why: Preserve offline review after temporary inputs retire.
- Impact: The daily report relies on the stage image set. Historical diagnostics remain readable.
- Validation: CLI publication, local viewer, provenance and missing-image regression.
- [Detail record](../entries/2026/2026-12/CR-20261212-105-daily-images.md)
