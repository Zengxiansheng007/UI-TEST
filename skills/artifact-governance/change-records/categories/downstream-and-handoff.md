# Downstream Change Ledger

## Purpose

Record handoff effects.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-520 | downstream-and-handoff | changed | 核验归档中的步骤证据、旧版和只读补拍 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-416 | downstream-and-handoff | changed | 核对归档时的复核原件及结论 | applied |

- [CR-20261212-314 · Stage evidence review](../entries/2026/2026-12/CR-20261212-314-evidence-review.md)
| 2026-12-24 | CR-20261224-735 | downstream-and-handoff | fixed | 按介质内证据复算两路阶段判定 | applied |

## Detailed Records

### CR-20261214-520 - 核验归档中的步骤证据、旧版和只读补拍

- Section changed: downstream-and-handoff
- Before: 原有盘点可能遗漏补拍回执、历史快照或 Midscene 复核答复，离线恢复后无法查全原有依据。
- After: 按本批阶段识别旧版、答复和只读补图。用执行方原有证据读取器独立核实对象、时点和图片归属，核查原件与补拍索引的一致性，归档读取时只使用包内对象。异常转待核，保留旧包的核验范围。
- Why: Web 探索执行一致性与阶段报告 T20
- Impact: 既有运行原件保留。仅隔离合成验证。不得将试验批准用于其他运行或真实工作副本。
- Validation: 本地历史及证据联验 62 项，另以一次性合成阶段核对预期修订后归档、恢复及原版保留。
- Detail record: [CR-20261214-520](../entries/2026/2026-12/CR-20261214-520-web-consistency.md)


### CR-20261212-314 - Stage evidence review

- Section changed: downstream-and-handoff
- Before: 更正模块后旧入口可能只保留跳转页。
- After: 登记旧入口和实际正文依赖，按归档记录核实一次更正，再改写正文链接。统一核对原图持久路径。
- Why: #94 / #95 review
- Impact: artifact-governance candidate
- Validation: origin-green
- Detail record: [CR-20261212-314 · Stage evidence review](../entries/2026/2026-12/CR-20261212-314-evidence-review.md)

### CR-20261213-416 - 核对归档时的复核原件及结论

- Section changed: downstream-and-handoff
- Before: 已裁决的 Chrome 批次在离线环境缺少复核核验。
- After: 盘点绑定答复和本次探索计划，从归档副本的观察及步骤重算复核，逐项核对规划、报告和有效结论。恢复入口标明原判组数、发生次数和答复版次。
- Why: UI-TEST #114 T16，N12、N14、N17。
- Impact: 仅隔离归档核验，沿用原判及操作授权。
- Validation: 本机 T16 隔离归档恢复和离线回归，见详情。
- Detail record: [CR-20261213-416](../entries/2026/2026-12/CR-20261213-416-archive-review.md)

### CR-20261224-273 - 隔离归档内核对两路探索原计划

- Section changed: downstream-and-handoff
- Before: Midscene 封存计划遗失时缺少归因，归档尝试与当时计划没有逐项比对。
- After: 归档前核对两路交互探索的已登记计划。缺少当时计划时保留工作副本并查明缺口。核对每次尝试的计划摘要、入口和身份，恢复只读已核实的归档原件。历史缺项不推断为已执行，不转移执行或写入权限。
- Why: #117 v1.3，#167 对当时版本、有效意见和历史原件的要求。
- Impact: 影响本套件内的探索交付、查询与归档核验，不改变执行权限。
- Validation: checks/167/implementation 下的 green-retention.txt、green-mid-restore.txt 和 artifact-governance-strict.txt
- Detail record: [CR-20261224-273](../entries/2026/2026-12/CR-20261224-273-stage-delivery.md)

### CR-20261224-735 - 按介质内证据复算两路阶段判定

- Section changed: downstream-and-handoff
- Before: 旧版复核漏掉原件依赖、版本统计和完整历史身份。
- After: 在盘点和离线查验中核对阶段内原始 JSON、投影摘要和原件摘要，隔离重建后使用同版判定和历史答复。按页头完整运行号与阶段核对旧 HTML。
- Why: #117 v1.3，#170 双轴复核。
- Impact: 保留原判，并按同一来源复核交付。
- Validation: snapshot-green.log、archive-green.log
- Detail record: [CR-20261224-735](../entries/2026/2026-12/CR-20261224-735-review-repair.md)
