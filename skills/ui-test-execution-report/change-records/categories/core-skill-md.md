# V5 report entry requirements

- [CR-20261124-138 · 阶段交付复核修复](../entries/2026/2026-11/CR-20261124-138-stage-publication-review.md)

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-11-18 | [CR-20261118-003](../entries/2026/2026-11/CR-20261118-003-v5-report.md) | V5 report entry requirements | Contract update | Consume canonical V5 | Locally verified |


---

# Core Skill MD Change Ledger

## Purpose

Track core-skill-md changes for this candidate Skill.

## Outline

- [CR-20261212-105 · Daily stage screenshots](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-08-22 | CR-20260822-001 | core-skill-md | changed | Require canonical RunResult v2 and make reports read-only hash-preserving projections. | validated |

## Detailed Records

### CR-20261120-025 - Session report

Guide reviewers to the controller session entry and the caller's process observation. [Change and validation](../entries/2026/2026-11/CR-20261120-025-session-report.md)

### CR-20260822-001 - ui-test-asset-governance

- Section changed: core-skill-md.
- Before: the copied global baseline predated the approved asset-governance requirements.
- After: Require canonical RunResult v2 and make reports read-only hash-preserving projections.
- Why: close the approved UI-Test asset-governance requirements.
- Impact: candidate package only; no global installation.
- Validation: candidate quality, behavior and sensitive-data checks.
- Detail record: `../entries/2026/2026-08/CR-20260822-001-ui-test-asset-governance.md`.

- [CR-20261127-058 · Selected stage report owner](../entries/2026/2026-11/CR-20261127-058-report-suite.md) — Delegate prior commands and imports to the selected report owner.

### CR-20261212-105 - Daily stage screenshots

- Section changed: core-skill-md
- Before: Daily reports relied on embedded screenshot bytes.
- After: Verified originals are addressed relative to the daily report.
- Why: Preserve offline review after temporary inputs retire.
- Impact: The daily report relies on the stage image set. Historical diagnostics remain readable.
- Validation: CLI publication, local viewer, provenance and missing-image regression.
- [Detail record](../entries/2026/2026-12/CR-20261212-105-daily-images.md)
