# CR-20261215-531 - 发送断线后只读对账与独立新数据

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T31 |
| Baseline | 77de29fc26a4369de8ac2b7e00a5638ce82eeb09 |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-531 |

## Summary

发送断线后只读对账与独立新数据

## Context And Problem

原任务写入预留不能独立核实跨任务同对象重发或解释断线后状态。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/attempt_binding.cjs、scripts/exploration_stage.cjs、scripts/first_consent.cjs、scripts/linked_stage.cjs、scripts/p1_selection.cjs、scripts/reconcile.cjs、tests/linked_stage.test.cjs | T31 | 发送断线后只读对账与独立新数据 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

按原包和当前同页记录逐例对账，原任务和项目实际对象的写入次数均保留。明确新任务使用许可内的新数据。

## Impact Analysis

原任务写入预留不能独立核实跨任务同对象重发或解释断线后状态。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地 T31 的 green1、green2、green4、cross-exit 及当前候选复验日志。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T31 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T31 验证记录。

## Risks And Follow-up

本机隔离合成样本。项目原件需完整保留，动态引用不明时停止。未验证全局宿主强制边界。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T31
