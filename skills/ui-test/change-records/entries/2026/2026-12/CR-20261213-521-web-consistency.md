# CR-20261213-521 - 从三个入口核对动态目标、交互选择与关联用例的适用能力

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / downstream-and-handoff / safety-and-governance / scripts-and-validation |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T21 |
| Baseline | c7246645e38ad75c8ef6ed31cd74e08a29b7ca15 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-521 |

## Summary

从三个入口核对动态目标、交互选择与关联用例的适用能力

## Context And Problem

套件目录没有列出三类触发条件。原执行器已支持对应处理，使用者缺少按当前动作判断覆盖与停点的共同入口。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/capabilities.json、references/selected-workflow.md、tests/test_exploration_navigation.py | T21 | 从三个入口核对动态目标、交互选择与关联用例的适用能力 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

通过所选套件目录及各包入口导航到原执行器，动作前逐项核对监测、写入保护、同页核验和登记。区分辅助缺口、安全后续、必验不足与不派发条件。保留独立交付边界。

## Impact Analysis

套件目录没有列出三类触发条件。原执行器已支持对应处理，使用者缺少按当前动作判断覆盖与停点的共同入口。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 隔离阶段 scope21 两例只读，普通附注继续，必验无报错缺证。pytest test_exploration_navigation.py 及双路线回归见 T21 实现与回归。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T21 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T21 验证记录。

## Risks And Follow-up

合成页适配器，不接触真实业务或模型。新对话发现与集成复核另验。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T21
