# CR-20261227-754 - 按监测结束时的完整历史核对即时回执

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3 第 120、162–165 行，运管 #140 第 5、7 项，W12 规格复审 |
| Baseline | 01df652531248f0d819af6b1a2357bc5ccbde44d |
| Author | Codex |
| Related Records | CR-20261227-753 |

## Summary

提交写入结论前按已经关闭的监测窗口复核 Midscene 即时帧。冲突项保留原始读值与证据，业务结论列未核实。

## Context And Problem

采样结束至窗口关闭之间，同文提示可能消失再现。原生读值一度判为通过，交付按完整历史核对时却因无法唯一归属而拒绝整步。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs、scripts/interactive_native.cjs | runInteractive、closeReceipt | 结算前对完整历史复核，保留原停点、写入及独立观察。 |
| scripts/ui_test_core/native_results.py | receipt_history、verify_receipt_conflict | 共用时间窗与原件核验，分别判断有效提示和归属冲突。 |
| scripts/ui_test_core/interactive_native.py、interactive_publish.py | 行校验与交付 | 核冲突、未核字段、同对象、同动作、帧与原始引用。 |
| references/interactive-exploration.md | 即时回执 | 说明采后隐藏、再现和相同毫秒的判据。 |
| tests/native_stop.test.cjs、tests/test_native_interactive.py | 晚到提示 | 实测收尾、登记、首发报告、重开及损坏对照。 |

## Decision And Alternatives

复用封窗后的信号和现有原生证据判据。保留调用时的真实观察，不丢弃重复事件，不延长观察，不增加操作。冲突只可证明归属不足，不能据此确认写入。历史原件继续按原判据重开。

## Detailed Change

在写入登记和依赖检查前复核。单纯在观察后隐藏可保留原判。无法证实唯一归属时，receipt_conflict 保存原项，原任务和原件不变。即时业务项列未核实，其他项独立保留。初判受理降为未知，保留已有停点。已登记删除查回仍沿用独立判据。投影重核动作、时间、对象、原生任务、同批证据摘要及完整历史。

## Impact Analysis

应用于单项和成对即时原生断言。监测异常继续逐条记录。无新增许可、重派或跨阶段行为。无历史迁移。缺口不能作为通过证据。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原问题 | runInteractive 后 reconcile | 创建与编辑同文再现两例被拒，单隐藏对照可交付 | late-red.log、replay-red.log |
| 封窗 | node --test | 单项与成对采样、保留独立失败与无关事件 | node-target.log、node-final.log |
| 交付 | pytest test_native_interactive.py | 历史缺失、换对象、帧错位和伪通过反例，含首发与封存重开 | cross-red-2.log、cross-green.log、expanded.log、py-target.log |
| 变更记录和增量检查 | validate_create_skill.py --require-change-records、扫描 | 实际结果见本轮回执 | skill.log、scan.json |

## Safety And Privacy

只用离线合成数据和本地工具，无真实浏览器、业务、模型或设备操作。无全局安装和远端修改。

## Risks And Follow-up

未运行全量 CI、真实宿主及现场验收。本候选仍待独立评审。重开可验证原件一致性，不能替代现场取证。

Refs: #117 / #140，checks/140/receipt-W13/result.md。
