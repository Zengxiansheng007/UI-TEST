# CR-20261214-613 - 按对话框归属和写入时段核对即时提示

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T13 |
| Baseline | 995021c759d78a89b237e4941c0581435a4257f6 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-613 |

## Summary

按对话框归属和写入时段核对即时提示

## Context And Problem

通用提示可能抢先占用回执图，确认框可重叠匹配多个通道，后续导航还会使已核实的写入反馈失去时段归属。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md、scripts/interactive.cjs、scripts/interactive_monitor.cjs、scripts/ui_test_core/interactive_projection.py、tests/interactive.test.cjs、tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | T13 | 按对话框归属和写入时段核对即时提示 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

共用监测保留对话框归属和异常，交互选择及离线核对区分本次动作、其他动作和无来源提示。核实同对象回读、唯一受理响应及单一成功事件与本次已核图一致，才允许在后续导航前的该时段作为附注。旧封存保持原判。

## Impact Analysis

通用提示可能抢先占用回执图，确认框可重叠匹配多个通道，后续导航还会使已核实的写入反馈失去时段归属。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地 #117 集成复审 995021c7，交互及标准事件 26 项、双路线投影 16 项。见 green4.log、green3.log。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T13 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T13 验证记录。

## Risks And Follow-up

本地合成回归。实际页面效果与图像内容另验，不新增写入或业务权限。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T13
