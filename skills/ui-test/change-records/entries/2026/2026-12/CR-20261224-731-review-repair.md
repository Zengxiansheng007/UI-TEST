# CR-20261224-731 - 中断投影保留已读事实并分列技术项

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.3 · #170 双轴审查 |
| Baseline | 5cc4f772a8121a4c5827fb27bfa7070a080beffa |
| Author | Codex |
| Related Records | #170 |

## Summary

中断投影保留已读事实并分列技术项。

## Context And Problem

交互核验后项中断会丢失前项，技术读值误参与业务判定。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/ui-test/scripts/interactive.cjs | #170 | 中断投影保留已读事实并分列技术项 |
| skills/ui-test/scripts/interactive_native.cjs | #170 | 中断投影保留已读事实并分列技术项 |
| skills/ui-test/scripts/ui_test_core/interactive_projection.py | #170 | 中断投影保留已读事实并分列技术项 |
| skills/ui-test/tests/test_native_interactive.py | #170 | 中断投影保留已读事实并分列技术项 |
| skills/ui-test/tests/interactive.test.cjs | #170 | 中断投影保留已读事实并分列技术项 |

## Decision And Alternatives

继续从已核实的原件按项判定。任一项缺证时保留缺口，不能用整步状态代替逐项来源。

## Detailed Change

沿用正式断言者和时序校验，先保留可核实读值、缺口和中断，再停止。技术项单列，不能凭技术项确认写入。

## Impact Analysis

已封存的原始观察和审批范围不变。历史查询及下游判断按各自原始来源复核。

## Validation Evidence

本地受控任务为“核对本次报告结论和可复用的原件”。证据相对 checks/170/review-f052977/repair。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 受控正反检查 | pytest 或 node --test，参数在日志首行 | 通过 | partial-green.log、technical-green.log、tech-write-green.log、interactive-green.log |
| Skill 包和索引 | validate_create_skill.py 常规及 --require-change-records | 见候选日志 | package-731-base.log、package-731-strict.log |

## Safety And Privacy

仅隔离合成输入。新增内容敏感项检查见 scan.json。不调用真实业务、模型或外部服务。

## Risks And Follow-up

仅验证本地候选行为。对应现场资格、完整套件和正式 PR 另行核对。

Refs: #117、#170
