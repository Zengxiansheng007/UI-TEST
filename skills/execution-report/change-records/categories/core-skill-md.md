# Core Skill

## Purpose

Track offline report selection instructions.

## Outline

- 2026-12-12 · CR-20261212-403 · Chrome transient feedback · changed · applied

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-411 | core-skill-md | changed | 按明确的用户答复记录裁决与改判，核对当前结论。 | validated |
| 2026-12-12 | CR-20261212-101 | Chrome progress and failed expectations | changed | Show completion independently of final passes and preserve each attempt and difference in the offline report. | applied |

- [CR-20261212-108 · Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

- [CR-20261212-107 · Shared reports](../entries/2026/2026-12/CR-20261212-107-shared-reports.md)

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- [CR-20261212-105 · Daily stage screenshots](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

The formal stage reader accepts the original journal path and batch ID.

## Detailed Records

### CR-20261213-411 - 更新原阶段报告的复核结论

- Section changed: core-skill-md
- Before: 仅可读取额外异常的初判。
- After: 按明确的用户答复记录裁决与改判，核对当前结论。
- Why: UI-TEST #114 T11 及 Q008。
- Impact: 从封存原件和本批有效答复呈现整例、步骤和历次答复，更新日常正文、执行摘要与当次登记。
- Validation: 对照隔离四例、二十加一、T03 路径重定位衍生样本及双包测试。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261213-411-review-decisions.md)

### CR-20261212-403 - Chrome transient feedback

- Section changed: core-skill-md
- Before: The final page state alone could mask an earlier visible error.
- After: Show the original Chrome feedback window, status and each occurrence in the daily report.
- Why: UI-TEST #114 T03
- Impact: Local Chrome exploration and offline reporting
- Validation: Controlled step, publication and report tests
- Detail record: [CR-20261212-403](../entries/2026/2026-12/CR-20261212-403-transient-feedback.md)

### CR-20261212-101 - Chrome progress and failed expectations

- Section changed · core-skill-md
- Before · A failed intermediate expectation prevented delivery of later checks.
- After · Show completion independently of final passes and preserve each attempt and difference in the offline report.
- Why · UI-TEST #114 T01 requires independent progress and result evidence.
- Impact · The Chrome case maintains its existing formal review boundary.
- Validation · Controlled adapter, publication and report regressions.
- Detail record · [Chrome progress and failed expectations](../entries/2026/2026-12/CR-20261212-101-chrome-read-progress.md)

- [CR-20261127-079 · Offline batch report](../entries/2026/2026-11/CR-20261127-079-batch-reader.md)

### CR-20261212-105 - Daily stage screenshots

- Section changed: core-skill-md
- Before: Daily reports relied on embedded screenshot bytes.
- After: Verified originals are addressed relative to the daily report.
- Why: Preserve offline review after temporary inputs retire.
- Impact: The daily report relies on the stage image set. Historical diagnostics remain readable.
- Validation: CLI publication, local viewer, provenance and missing-image regression.
- [Detail record](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

### CR-20261212-106 - Module reports

- Section changed: core-skill-md
- Before: Consumers assumed a stage-local report.html.
- After: Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

### CR-20261212-108 - Portable HTML

- Section changed: core-skill-md
- Before: Daily reports depended on relative files.
- After: Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point.
- Why: UI-TEST #108 requires one offline file on explicit request.
- Impact: Original catalog, reports, attempts and archives remain unchanged.
- Validation: See #108 local results in the detail record.
- Detail record: [Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

### CR-20261212-107 - Shared reports

- Section changed: core-skill-md
- Before: Only the first delivered case determined one directory.
- After: Resolve start modules from approved cases, create checked links and retarget them after correction.
- Why: #107 requires shared access despite out-of-order completion.
- Impact: Each stage retains one body, identity and evidence set.
- Validation: See the shared-report regression and offline receipts.
- Detail record: [Shared reports](../entries/2026/2026-12/CR-20261212-107-shared-reports.md)
