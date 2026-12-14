# CR-20261215-710 - 复查任务授权、接收范围与现场提示

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审 |
| Baseline | 52c636a8872586bdaba65e462d4f6dd1dc5a1040 |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-710 |

## Summary

复查任务授权、接收范围与现场提示

## Context And Problem

日志丢失、缺少许可、撤销和接收人变更可能未能及时停止。补探可能扩大期限，关联停点可能误挡独立例，部分业务提示丢失。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md、scripts/effect_guard.cjs、scripts/interactive.cjs、scripts/interactive_monitor.cjs、scripts/ui_test_core/interactive_flow.py、tests/interactive.test.cjs、tests/poc_sample.cjs、tests/test_interactive.py、tests/test_poc_evidence.py | #117 集成复审 | 复查任务授权、接收范围与现场提示 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

使用原任务账本与逐步许可，保留补探字段的期限，按关联依赖分组。接收信息缺失时核对当页版本。保留安全业务反馈并分别捕获提示与回执。

## Impact Analysis

日志丢失、缺少许可、撤销和接收人变更可能未能及时停止。补探可能扩大期限，关联停点可能误挡独立例，部分业务提示丢失。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 集成复审 CR-20261215-710 受控替身红绿与相邻回归。授权、撤销、版本和原文均从现有入口检查。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | #117 集成复审 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 #117 集成复审 验证记录。

## Risks And Follow-up

本机合成与受控替身。真实项目、真实模型、独立宿主强制与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审
