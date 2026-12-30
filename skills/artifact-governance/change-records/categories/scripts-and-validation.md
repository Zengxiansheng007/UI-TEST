# scripts-and-validation

## Purpose

Record scripts-and-validation changes.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-24 | CR-20261224-170 | scripts-and-validation | changed | 归档测试明确声明双检请求 | applied |
| 2026-12-14 | CR-20261214-520 | scripts-and-validation | changed | 核验归档中的步骤证据、旧版和只读补拍 | applied |


- [CR-20261212-314 · Stage evidence review](../entries/2026/2026-12/CR-20261212-314-evidence-review.md)

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-416 | scripts-and-validation | changed | 核对归档时的复核原件及结论 | applied |
| 2026-12-12 | CR-20261212-112 | scripts-and-validation | changed | 恢复模块入口与更正前链接 | validated |
| 2026-12-12 | CR-20261212-111 | scripts-and-validation | changed | 独立归档与原图归属核验 | validated |
| 2026-12-12 | CR-20261212-110 | scripts-and-validation | changed | 报告图片与阶段保留预演 | validated |
| 2026-12-24 | CR-20261224-735 | scripts-and-validation | fixed | 按介质内证据复算两路阶段判定 | applied |

## Detailed Records

### CR-20261214-520 - 核验归档中的步骤证据、旧版和只读补拍

- Section changed: scripts-and-validation
- Before: 原有盘点可能遗漏补拍回执、历史快照或 Midscene 复核答复，离线恢复后无法查全原有依据。
- After: 按本批阶段识别旧版、答复和只读补图。用执行方原有证据读取器独立核实对象、时点和图片归属，核查原件与补拍索引的一致性，归档读取时只使用包内对象。异常转待核，保留旧包的核验范围。
- Why: Web 探索执行一致性与阶段报告 T20
- Impact: 既有运行原件保留。仅隔离合成验证。不得将试验批准用于其他运行或真实工作副本。
- Validation: 本地历史及证据联验 62 项，另以一次性合成阶段核对预期修订后归档、恢复及原版保留。
- Detail record: [CR-20261214-520](../entries/2026/2026-12/CR-20261214-520-web-consistency.md)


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

### CR-20261213-416 - 核对归档时的复核原件及结论

- Section changed: scripts-and-validation
- Before: 已裁决的 Chrome 批次在离线环境缺少复核核验。
- After: 盘点绑定答复和本次探索计划，从归档副本的观察及步骤重算复核，逐项核对规划、报告和有效结论。恢复入口标明原判组数、发生次数和答复版次。
- Why: UI-TEST #114 T16，N12、N14、N17。
- Impact: 仅隔离归档核验，沿用原判及操作授权。
- Validation: 本机 T16 隔离归档恢复和离线回归，见详情。
- Detail record: [CR-20261213-416](../entries/2026/2026-12/CR-20261213-416-archive-review.md)

### CR-20261224-170 - 归档测试明确声明双检请求

- Section changed: scripts-and-validation
- Before: 历史样本预设任何探索重建均需双检。
- After: 在隔离测试中先申请双检，再保留原有历史快照、重建与恢复的全部断言。未修改归档产品。
- Why: 联合规格 v1.3 N16 与 N17
- Impact: 探索报告的复核、收件和下游查询
- Validation: 见 #166 的受控回归与候选包检查
- Detail record: [CR-20261224-170](../entries/2026/2026-12/CR-20261224-170-review-scope.md)

### CR-20261224-273 - 隔离归档内核对两路探索原计划

- Section changed: scripts-and-validation
- Before: Midscene 封存计划遗失时缺少归因，归档尝试与当时计划没有逐项比对。
- After: 归档前核对两路交互探索的已登记计划。缺少当时计划时保留工作副本并查明缺口。核对每次尝试的计划摘要、入口和身份，恢复只读已核实的归档原件。历史缺项不推断为已执行，不转移执行或写入权限。
- Why: #117 v1.3，#167 对当时版本、有效意见和历史原件的要求。
- Impact: 影响本套件内的探索交付、查询与归档核验，不改变执行权限。
- Validation: checks/167/implementation 下的 green-retention.txt、green-mid-restore.txt 和 artifact-governance-strict.txt
- Detail record: [CR-20261224-273](../entries/2026/2026-12/CR-20261224-273-stage-delivery.md)

### CR-20261224-735 - 按介质内证据复算两路阶段判定

- Section changed: scripts-and-validation
- Before: 旧版复核漏掉原件依赖、版本统计和完整历史身份。
- After: 在盘点和离线查验中核对阶段内原始 JSON、投影摘要和原件摘要，隔离重建后使用同版判定和历史答复。按页头完整运行号与阶段核对旧 HTML。
- Why: #117 v1.3，#170 双轴复核。
- Impact: 保留原判，并按同一来源复核交付。
- Validation: snapshot-green.log、archive-green.log
- Detail record: [CR-20261224-735](../entries/2026/2026-12/CR-20261224-735-review-repair.md)
