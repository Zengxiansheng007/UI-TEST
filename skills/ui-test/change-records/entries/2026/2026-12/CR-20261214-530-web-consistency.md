# CR-20261214-530 - 按同一任务核对送审、审批和发送

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T30 |
| Baseline | 638b445bbb8fd2e61884e4c8aefd70bf18e5a5e1 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-530 |

## Summary

按同一任务核对送审、审批和发送

## Context And Problem

已授权的组合没有与各次写入的页面字段逐项核对。审批展示失败可能误挡已核实的后续步骤。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md、scripts/effect_guard.cjs、scripts/interactive.cjs、scripts/ui_test_core/interactive_flow.py、tests/interactive.test.cjs、tests/test_interactive.py | T30 | 按同一任务核对送审、审批和发送 |
| tests/test_attempt_binding.py | T30 | 改包必须保留原业务前提、自动保存与仅展示断言的判定范围，变更不当作定位修复 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

核对授权对象、账号、接收范围、业务状态和剩余次数。保留同页读值、审批双动作和自然回执。审批结果已核实且仅有展示差异时保留原判继续，结果未知或身份变化立即停止。先核对业务字段来源，再保留证据，拒绝项不得留入停点。

## Impact Analysis

已授权的组合没有与各次写入的页面字段逐项核对。审批展示失败可能误挡已核实的后续步骤。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | linked_stage.test.cjs、interactive.test.cjs、test_interactive.py、test_attempt_binding.py 与本机受控页面，对照 T30 验收及运行验证日志。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T30 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T30 验证记录。

## Risks And Follow-up

仅本地受控测试。真实项目、独立宿主控制及安装另验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T30
