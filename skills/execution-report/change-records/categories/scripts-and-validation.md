# Scripts and validation

## Purpose

Track report reader behavior and its executable verification.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-102 | 阶段交付区分计划与尝试 | fixed | 旧件按核实的尝试数重建，标记计划引用和候选回执，最后动作只取实际派发。 | applied |
| 2026-12-12 | CR-20261212-101 | Chrome progress and failed expectations | changed | Show completion independently of final passes and preserve each attempt and difference in the offline report. 以末个获准回读判断完整和通过，批准范围外的步骤仍未执行，正式推进仍受限。 | applied |

- CR-20261207-101 · Exploration evidence

The selected report owner reads recorded observations or V5 sessions independently.

## Detailed Records

### CR-20261212-102 - 阶段交付区分计划与尝试

- Section changed: scripts-and-validation
- Before: 无步骤和执行材料缺失共用原有发布路径。
- After: 先核对已记录前缀及未启动条件，再投影计划。未启动的批次保留停点，避免进入下一阶段。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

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
