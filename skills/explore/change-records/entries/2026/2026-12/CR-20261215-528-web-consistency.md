# CR-20261215-528 - Midscene 分项授权、撤销和派发前复查

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T28 |
| Baseline | 77de29fc26a4369de8ac2b7e00a5638ce82eeb09 |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-528 |

## Summary

Midscene 分项授权、撤销和派发前复查

## Context And Problem

项目许可只支持整组匹配，任务启动后未回读最新决定。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/first-consent.md、scripts/exploration_stage.cjs、scripts/first_consent.cjs、scripts/interactive.cjs、scripts/linked_stage.cjs、scripts/model_destination.cjs、scripts/page_actions.cjs、scripts/p1_selection.cjs、scripts/project_consent.cjs、scripts/stage_monitor.cjs、scripts/step_takeover.cjs、tests/model_destination.test.cjs | T28 | Midscene 分项授权、撤销和派发前复查 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

两个入口按单个组合列出差异，保留长期和仅本次决定。查看及变更不启动业务。恢复、写入和各次模型传输核对有效范围，保留已用次数和未知结果。

## Impact Analysis

项目许可只支持整组匹配，任务启动后未回读最新决定。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_first_consent.py、model_destination.test.cjs 和 T28 本地证据 |
| 同任务 P1 复用 | tests/p1_consistency.test.cjs | 同任务与项目范围均只问新目标 | green11.log |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T28 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T28 验证记录。

## Risks And Follow-up

本地项目、受控模型和页面替身。真实项目、独立宿主约束及安装另验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T28
