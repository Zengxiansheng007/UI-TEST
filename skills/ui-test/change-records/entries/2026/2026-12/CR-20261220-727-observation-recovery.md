# CR-20261220-727 - 区分页面读取超时与范围失效，保留写入后的业务回读

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261220-V12 #117 N06 N34 N36 N37 |
| Baseline | 3b91c4d + archived working tree f6e416f5340e |
| Author | Codex |
| Related Records | CR-20261220-141 |

## Summary

页面只读检查超时可在原范围内再读一次。最后一次写入动作派发后，即时截图超时或未覆盖文档时，保留取证缺口并核实本次写入的业务结果。

## Context And Problem

旧版把页面探测异常统一记为范围失效。即时截图失败会先于业务回读终止，即使还有同页证据可以安全核实，也可能将写入留为未知。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/poc_boundary.cjs | inspect | 约束只读重试并区分再次超时 |
| scripts/interactive.cjs | validate、capture、checkRetry、结算 | 复核许可和现场，保留缺图原判 |
| scripts/ui_test_core/interactive_projection.py | receipt_gap、pages、步骤投影 | 核验原件、时序、对象、最终图，展示缺口和重读次数 |
| references/interactive-exploration.md | 仅恢复只读检查，保留即时回执缺口 | 记录适配器要求和不可恢复条件 |
| tests/poc_sample.cjs、tests/test_poc_evidence.py | 业务页探测 | 超时、换页、撤销和登录隔离 |
| tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | 写入和报告回读 | 缺图、拒绝、歧义及重开防重 |

## Decision And Alternatives

页面检查只恢复无副作用的读操作。认证、撤销、页面变化和未明确分类的异常仍停。保留原始证据缺口，禁止用后来的图代替即时反馈，也不重办原操作。

## Detailed Change

检查再次超时返回固定分类。缺图分支限于本步最后一项已派发的写入，且采集原因属于超时或未覆盖文档。继续前重新查验许可、页面和文档来源。报告发布时核对首次采集原件、缺证记录与后续同页核验。原先的串行写入仍需唯一可归属的自然回执。

## Impact Analysis

影响两种交互式执行器共用的检查和报告链路。适配器须明确区分只读超时。历史完整回执仍走原有核验。提交前证据、视觉拒绝及未知结果的停止规则保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 检查与证据回归 | 两个 Python 测试模块定向回归 | 15 项通过 | 本地诊断记录 focused-v2.log |
| 适配器对照 | 现场包隔离副本的 Node 测试 | 42 项通过 | 本地诊断记录 adapter-verified.log，未运行模型 |
| 实际浏览器合成页 | 官方 Chrome DevTools MCP 操作及同页 Playwright 回读，注入两次采集故障 | 两例走完，一例计通过 | 单击一次、自然写入一次、重开仍仅一份写入记录，首例保留回执缺口 |

## Safety And Privacy

本地合成页面只使用虚构数据，未访问业务站点。固定分类不保存原异常文本。未扩大业务、模型或凭据授权。

## Risks And Follow-up

本地回归不能确认历史现场异常的原始类型。适配器需随新版本重新绑定。实际项目双路线验收、独立复核、PR 检查和全局安装均未由本次验证覆盖。

Refs: UIT-WEB-CONSISTENCY-20261220-V12 #117
