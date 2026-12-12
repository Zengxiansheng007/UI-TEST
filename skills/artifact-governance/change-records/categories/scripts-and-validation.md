# scripts-and-validation

## Purpose

Record scripts-and-validation changes.

## Outline

- [CR-20261212-314 · Stage evidence review](../entries/2026/2026-12/CR-20261212-314-evidence-review.md)

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-112 | scripts-and-validation | changed | 恢复模块入口与更正前链接 | validated |
| 2026-12-12 | CR-20261212-111 | scripts-and-validation | changed | 独立归档与原图归属核验 | validated |
| 2026-12-12 | CR-20261212-110 | scripts-and-validation | changed | 报告图片与阶段保留预演 | validated |

## Detailed Records

### CR-20261212-112 - 恢复模块入口与更正前链接

- Section changed: scripts-and-validation
- Before: 恢复后只有归档阅读器，原工作目录不可访问时无法从业务模块查回。
- After: 恢复包内按阶段所有者记录生成相对入口，校验路径与冲突。
- Why: #112 需要原模块与项目登记指向同一历史阶段。
- Impact: 已有归档、当前用例和业务原件不变。
- Validation: 离线模块、重试、非法路径及隔离副本核验。
- Detail record: [CR-20261212-112](../entries/2026/2026-12/CR-20261212-112-restore-modules.md)

### CR-20261212-111 - 独立归档与原图归属核验

- Section changed: scripts-and-validation
- Before: 模块报告与阶段记录共用解析基准，换图时缺少步骤。
- After: 分别定位运行文件和展示链接，核对索引与使用方，指出变化原图。
- Why: #111 在没有便携件或原目录的情况下独立核实已批准材料。
- Impact: 盘点、归档读通与释放前变更说明。
- Validation: 离线归档回归、公开历史副本和隔离异常核验。
- Detail record: [CR-20261212-111](../entries/2026/2026-12/CR-20261212-111-offline-archive.md)


### CR-20261212-110 - 报告图片与阶段保留预演

- Section changed: scripts-and-validation
- Before: 未扫描模块目录，未按报告 URL 处理步骤索引图片。
- After: 盘点模块目录，按正文解析图片，保留已知使用方并标记异常索引。
- Why: #110 G02 与 G03 要求按实际阶段核实共享图。
- Impact: 手动、定时预演和项目盘点使用相同使用方。
- Validation: CLI 预演、共享图片与保护项回归。
- Detail record: [CR-20261212-110](../entries/2026/2026-12/CR-20261212-110-report-retention.md)

- [CR-20261209-288 · 双路线探索目录](../entries/2026/2026-12/CR-20261209-288-dual-exploration-catalog.md)

- [CR-20261127-068](../entries/2026/2026-11/CR-20261127-068-artifact-governance.md)

### CR-20261212-314 - Stage evidence review

- Section changed: scripts-and-validation
- Before: 更正模块后旧入口可能只保留跳转页。
- After: 登记旧入口和实际正文依赖，按归档记录核实一次更正，再改写正文链接。统一核对原图持久路径。
- Why: #94 / #95 review
- Impact: artifact-governance candidate
- Validation: origin-green
- Detail record: [CR-20261212-314 · Stage evidence review](../entries/2026/2026-12/CR-20261212-314-evidence-review.md)
