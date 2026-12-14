# CR-20261214-526 - Midscene 首次业务许可集中核对

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T26 |
| Baseline | c20740f3c9d046051fd9b91dd2eb91a73ce5d8f8 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-526 |

## Summary

Midscene 首次业务许可集中核对

## Context And Problem

旧入口检查任务包，缺单次任务的分项询问与重入记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/selected-workflow.md、scripts/ui_test_core/interactive_flow.py、scripts/ui_test_core/workflow.py、tests/test_first_consent.py | T26 | Midscene 首次业务许可集中核对 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

主入口按实际步骤与 Packet 核对，独立入口在阶段前复核。合并缺项、分列资料与人工中断，未准组合和依赖不派发。

## Impact Analysis

旧入口检查任务包，缺单次任务的分项询问与重入记录。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_first_consent.py、test_interactive.py、node --check 和 T26 验收日志 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T26 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T26 验证记录。

## Risks And Follow-up

隔离验证。实际项目执行、分发与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T26
