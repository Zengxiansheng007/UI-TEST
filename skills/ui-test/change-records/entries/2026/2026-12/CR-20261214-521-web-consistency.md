# CR-20261214-521 - 补充所选包的真实导入与关联身份绑定边界

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets / safety-and-governance / downstream-and-handoff / scripts-and-validation |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T21 |
| Baseline | 87b0ab6c0d4ec32d7d40431dca6f2f89669de554 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-521 |

## Summary

补充所选包的真实导入与关联身份绑定边界

## Context And Problem

首轮独立咨询未能直接从 Chrome 参考找到批次入口，也需要核查代码才能分清动态查行与已批准写入对象。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/selected-workflow.md、tests/test_exploration_navigation.py | T21 | 补充所选包的真实导入与关联身份绑定边界 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

在三个原参考中列明模块、导出和使用方式，明确完整名称的冻结条件、同页只读消歧与唯一标识提交后方可获知的停点。执行协议不变。

## Impact Analysis

首轮独立咨询未能直接从 Chrome 参考找到批次入口，也需要核查代码才能分清动态查行与已批准写入对象。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_exploration_navigation.py 四项通过，所选套件五模块真实导入，关联计划三个隔离对照。详见 T21 第二轮实现与回归。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T21 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T21 验证记录。

## Risks And Follow-up

接续 CR-20261213-521。只核实所选包和合成计划，未接入真实页面或模型，新对话与集成验收另核。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T21
