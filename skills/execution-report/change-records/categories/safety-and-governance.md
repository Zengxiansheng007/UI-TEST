# safety-and-governance

## Purpose

Record changes to safety-and-governance.

## Outline

- 2026-12-13 · CR-20261213-406 · Coverage and recovery · changed · applied

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-411 | safety-and-governance | changed | 只处理独立的额外异常，禁止扩权、擅改原判或派发业务操作。 | validated |

- 2026-12-12 · CR-20261212-404 · Technical impact · changed · applied

- 2026-12-12 · CR-20261212-403 · Chrome transient feedback · changed · applied

- [CR-20261212-108 · Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

- [CR-20261212-107 · Shared reports](../entries/2026/2026-12/CR-20261212-107-shared-reports.md)

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- [CR-20261212-105 · Daily stage screenshots](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

- CR-20261207-101 · Exploration evidence

## Detailed Records

### CR-20261213-411 - 更新原阶段报告的复核结论

- Section changed: safety-and-governance
- Before: 仅可读取额外异常的初判。
- After: 只处理独立的额外异常，禁止扩权、擅改原判或派发业务操作。
- Why: UI-TEST #114 T11 及 Q008。
- Impact: 从封存原件和本批有效答复呈现整例、步骤和历次答复，更新日常正文、执行摘要与当次登记。
- Validation: 对照隔离四例、二十加一、T03 路径重定位衍生样本及双包测试。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261213-411-review-decisions.md)

### CR-20261212-403 - Chrome transient feedback

- Section changed: safety-and-governance
- Before: The final page state alone could mask an earlier visible error.
- After: Show the original Chrome feedback window, status and each occurrence in the daily report.
- Why: UI-TEST #114 T03
- Impact: Local Chrome exploration and offline reporting
- Validation: Controlled step, publication and report tests
- Detail record: [CR-20261212-403](../entries/2026/2026-12/CR-20261212-403-transient-feedback.md)

- [CR-20261207-101](../entries/2026/2026-12/CR-20261207-101-web-exploration.md) · Display each actor, first blockage, takeover and subsequent read in the existing offline stage report.

### CR-20261212-105 - Daily stage screenshots

- Section changed: safety-and-governance
- Before: Daily reports relied on embedded screenshot bytes.
- After: Verified originals are addressed relative to the daily report.
- Why: Preserve offline review after temporary inputs retire.
- Impact: The daily report relies on the stage image set. Historical diagnostics remain readable.
- Validation: CLI publication, local viewer, provenance and missing-image regression.
- [Detail record](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

### CR-20261212-106 - Module reports

- Section changed: safety-and-governance
- Before: Consumers assumed a stage-local report.html.
- After: Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

### CR-20261212-108 - Portable HTML

- Section changed: safety-and-governance
- Before: Daily reports depended on relative files.
- After: Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point.
- Why: UI-TEST #108 requires one offline file on explicit request.
- Impact: Original catalog, reports, attempts and archives remain unchanged.
- Validation: See #108 local results in the detail record.
- Detail record: [Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

### CR-20261212-107 - Shared reports

- Section changed: safety-and-governance
- Before: Only the first delivered case determined one directory.
- After: Resolve start modules from approved cases, create checked links and retarget them after correction.
- Why: #107 requires shared access despite out-of-order completion.
- Impact: Each stage retains one body, identity and evidence set.
- Validation: See the shared-report regression and offline receipts.
- Detail record: [Shared reports](../entries/2026/2026-12/CR-20261212-107-shared-reports.md)

### CR-20261212-404 - technical impact

- Section changed: safety-and-governance
- Before: A single receipt summary could hide contradictory replies and related failures.
- After: Show request timing, transport, receipt values and required checks on the original step.
- Why: Preserve observed evidence independently of approval and write success.
- Impact: Chrome observation, delivery and review.
- Validation: T04 controlled write cases, HTML publication and package checks.
- Detail record: [Technical impact](../entries/2026/2026-12/CR-20261212-404-technical-impact.md)

### CR-20261213-406 - Coverage and recovery

- Section changed: safety-and-governance
- Before: Readback text could conceal clipping or an unavailable observer.
- After: Separate presentation, value, coverage, image timing and read-only recovery.
- Why: A recovered result cannot replace the first check.
- Impact: Scoped Chrome plans and offline daily reports.
- Validation: Controlled checks, package validation and isolated sample comparison tracked in T06.
- Detail record: [Coverage and recovery](../entries/2026/2026-12/CR-20261213-406-coverage-recovery.md)
