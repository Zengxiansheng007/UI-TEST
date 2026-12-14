# CR-20261215-532 - P1 原目标只读补查与新增目标集中选择

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T32 |
| Baseline | 797d5c6a5f299e81e68d1cd7b7fa086a02448b15 |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-532 |

## Summary

P1 原目标只读补查与新增目标集中选择

## Context And Problem

Midscene 只按显式步骤清单补探，原范围缺证也需重新选择。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p1-exploration.md、scripts/attempt_binding.cjs、scripts/exploration_stage.cjs、scripts/first_consent.cjs、scripts/p1_exploration.cjs、scripts/p1_selection.cjs | T32 | P1 原目标只读补查与新增目标集中选择 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

对照封存计划与原始观察，已准的原目标读值仅做必要抵达和补查。新增目标及缺少的许可一次列出，逐项核对选择和许可。保留原失败、监测缺口与待审事实。重开复用交接。Chrome 逐项批准和异常决定继续独立。

## Impact Analysis

Midscene 只按显式步骤清单补探，原范围缺证也需重新选择。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | tests/p1_consistency.test.cjs 及 P1 双路线、授权和尝试回归。详见本地 T32 验收。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T32 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T32 验证记录。

## Risks And Follow-up

合成页面、受控替身。正式业务、外部模型和独立宿主边界另验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T32
