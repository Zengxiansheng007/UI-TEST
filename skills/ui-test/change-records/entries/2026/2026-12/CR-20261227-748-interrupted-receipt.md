# CR-20261227-748 - 保留中断前的原生读值并拦截同次写入反证

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 联合规格 v1.3 与 #140 运管增补，W06 两轴复核 |
| Baseline | 76961a4c80e95997ac3ddeb6411b8da41ade4380 |
| Author | Codex |
| Related Records | CR-20261227-746, CR-20261227-747 |

## Summary

双项原生核验保留中断前已取得的读值及其任务，按本次写入归属、时序及可靠反证判断是否允许继续。

## Context And Problem

上一版仅在两项完整返回或异常带证明时保存原生观察。标题可单独决定直接受理，冲突回执和无信号也可能进入相同的后续流程。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_native.cjs、interactive.cjs | 原生核验与直接受理 | 分项检查后保留原件与任务，停后留缺口。 |
| scripts/interactive_monitor.cjs | 采样窗口 | 在采样前后核对文档、动作、节点和时序。 |
| scripts/durable_readback.cjs、scripts/ui_test_core/interactive_projection.py | 查回和重放 | 核对匹配中夹带的回滚及可选提示。 |
| tests | 执行与回放 | 撤销、文档变化、执行者报错、冲突、过期、空窗、展示差异及原件受损。 |
| references/interactive-exploration.md | 双项约定 | 写入与中断证据保持独立。 |

## Decision And Alternatives

沿用原任务、写入账与报告字段。释放冻结只能结束已采上下文。继续实时读取前仍须通过原许可与同文档检查。无法确认时禁止补读和重提。

## Detailed Change

核实每个原生观察后保留其副本。后续中断保留原停因与不可核实项。只有可证明的提示缺口能在重核后转到实时项。存在明确拒绝或回滚时，不凭标题、状态转移或成功响应确认受理。

## Impact Analysis

本次变更针对交互式 Midscene 双项写入。单项删除、Chrome 路线、正式 V5、模型接收范围和历史原件不扩展。现场写入证明沿用原参数顺序。

## Validation Evidence

证据目录为 checks/140/receipt-W07，候选提交与末轮统计见同目录 result.md。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 改前 | Node 与 Python 受控反例 | 复现中断丢项、采样冲突漏停和错误受理 | red-native.log、red-monitor-dispatch.log、red-direct.log、red-contains.log、red-pending.log |
| 调度与回执 | Node 串行回归 | 首轮 295 项通过 | node-g1.log |
| 中断回放 | Python 阶段投影、单次写入与原件复核 | 四种中断通过 | replay-stop-g1.log |
| 末轮回归 | Node、pytest、Skill 校验与扫描 | 按候选记录 | result.md |

## Safety And Privacy

限本地合成数据和隔离文件。未连接浏览器、业务系统、模型或设备。新增行扫描见 scan.json。

## Risks And Follow-up

本轮不证明现场入口、模型出口或整票通过。陌生且不符的提示按无法排除的冲突保留未知。仍需候选双轴复核及实际包验证。

Refs: #117, #140
