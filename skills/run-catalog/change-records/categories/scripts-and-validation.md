# Scripts and validation

## Purpose

Track changes to the published run catalog and query behavior.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-416 | scripts-and-validation | changed | 复用 Chrome 计划与尝试绑定 | applied |
| 2026-12-13 | CR-20261213-413 | scripts-and-validation | changed | 按项目、模块与待审状态查回本批 | validated |
| 2026-12-12 | CR-20261212-102 | 多例计划登记与缺证定位 | fixed | 查询沿用证据核查，损坏的受阻记录必须列为缺证。 | applied |

- [CR-20261212-109 · Catalog lookup and replay](../entries/2026/2026-12/CR-20261212-109-catalog-replay.md)

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- CR-20261209-288 · 双路线探索目录

## Detailed Records

### CR-20261212-102 - 多例计划登记与缺证定位

- Section changed: scripts-and-validation
- Before: 登记查回只查顶层计划身份，多例误报缺少执行版本。
- After: 在已核对摘要的批准清单逐例匹配，保留实际派发数和原件位置，尝试损坏时列缺口。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

- [CR-20261209-288 · 双路线探索目录](../entries/2026/2026-12/CR-20261209-288-dual-exploration-catalog.md)

### CR-20261212-106 - Module reports

- Section changed: scripts-and-validation
- Before: Consumers assumed a stage-local report.html.
- After: Register the relative report path and owner with the stage. Resolve origin from the execution summary folder.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

### CR-20261212-109 - Catalog lookup and replay

- Section changed: scripts-and-validation
- Before: The reader could omit missing evidence and could not reverse search an unbound Chrome plan.
- After: Combine date, status, route and version filters. Project verified Chrome plan digests into existing bindings.
- Why: UI-TEST #109 requires the same historical identity in new sessions and reconstructed catalogs.
- Impact: Retains stage identifiers and reads original artifacts for verification.
- Validation: See local #109 focused tests, runtime receipts and isolated rebuild.
- Detail record: [CR-20261212-109 · Catalog lookup and replay](../entries/2026/2026-12/CR-20261212-109-catalog-replay.md)

### CR-20261213-413 - 按项目、模块与待审状态查回本批

- Section changed: scripts-and-validation
- Before: 项目查询缺少异常复核版本，重发或登记中断可能留下旧统计。
- After: 在内存或项目 SQLite 中从原件与历次答复重建 stage_reviews。保留原尝试状态并返回有效统计与同步缺口。
- Why: UI-TEST #114 T13，N11、N12、N14、N17。
- Impact: 同一阶段的日常正文、跨模块入口和登记。原始判定与导出保留当时版本。
- Validation: 本机 T13 隔离副本、SQLite 和离线回归，见详情。
- Detail record: [CR-20261213-413](../entries/2026/2026-12/CR-20261213-413-review-catalog.md)

### CR-20261213-416 - 复用 Chrome 计划与尝试绑定

- Section changed: scripts-and-validation
- Before: 已裁决的 Chrome 批次在离线环境缺少复核核验。
- After: 从同一份计划和观察内容核对运行、摘要、分支和尝试。离线读取无需打开原工作路径。
- Why: UI-TEST #114 T16，N12、N14、N17。
- Impact: 仅隔离归档核验，沿用原判及操作授权。
- Validation: 本机 T16 隔离归档恢复和离线回归，见详情。
- Detail record: [CR-20261213-416](../entries/2026/2026-12/CR-20261213-416-archive-review.md)
