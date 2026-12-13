# CR-20261214-524 - 在原业务步骤内按当前页面和业务目标执行 Chrome 交互动作

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T24 |
| Baseline | 70de0e019e47cb1bfe9b50754a0b1f96c9af545a |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-524 |

## Summary

在原业务步骤内按当前页面和业务目标执行 Chrome 交互动作

## Context And Problem

原关联流程仅适用于固定可见字段与已声明的动作组合，无法表达通用的多动作选择与业务行切换。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/p0-runtime.md、scripts/chrome_step.cjs、scripts/interactive.cjs、tests/interactive_actor.test.cjs | T24 | 在原业务步骤内按当前页面和业务目标执行 Chrome 交互动作 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

保留原批次与单步入口，新增所选套件的交互执行器。逐动作验证同页身份、当前快照和业务行，等待授权并重新核验后才可调用官方工具。回传脱敏引用，结果未知时停止。

## Impact Analysis

原关联流程仅适用于固定可见字段与已声明的动作组合，无法表达通用的多动作选择与业务行切换。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地合成测试 interactive_actor.test.cjs 及原入口定向回归，详见 T24 实现目录。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T24 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T24 验证记录。

## Risks And Follow-up

此执行器依赖主工作流核准范围、监测、写入预留、独立回读和登记。受控替身不计入真实业务验收。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T24
