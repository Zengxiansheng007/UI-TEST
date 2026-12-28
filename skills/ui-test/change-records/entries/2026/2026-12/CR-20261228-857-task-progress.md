# CR-20261228-857 - 按原任务核齐串行探索段

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.4 W033、#197 |
| Baseline | 3e9874956c8d7769871420bdf497a52d3230368a |
| Author | Codex |
| Related Records | CR-20261228-854 |

## Summary

按原任务核齐串行探索段，区分连续性、核齐与业务判定。

## Context And Problem

两路缺少同候选逐步核齐结果，变更标题可能绕过原任务占用。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/task_progress.py | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| tests/task_progress.test.cjs | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| tests/test_task_progress.py | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| references/interactive-exploration.md | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| scripts/effect_guard.cjs | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| scripts/interactive.cjs | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| scripts/ui_test_core/chrome_continuation.py | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| scripts/ui_test_core/interactive_flow.py | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| scripts/ui_test_core/interactive_projection.py | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| scripts/ui_test_core/interactive_publish.py | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| tests/interactive_resume.test.cjs | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |
| tests/test_chrome_continuation.py | 按原任务核齐串行探索段 | 保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。 |

| tests/native_stop.test.cjs | 受控候选 | 隔离运行使用实际候选摘要。 |
| tests/test_native_interactive.py | 原生接续 | 缺少前段的离线样本仍交付当段停点，不合为独立完成。 |

## Decision And Alternatives

复用已有串行授权、原件、封存和执行者核验路径。重开后按原对象检查权限、占用与首次回执。

## Detailed Change

保留独立运行、阶段停点和写入实绩，按原任务与对象防重。重核原件，单独给出必验覆盖、业务判定和连续性。

## Impact Analysis

原运行独立登记。无原稿不授予业务核齐，跨候选不合并独立覆盖。报告由下游 T58 消费。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原生授权与后缀 | node --test serial_attempt.test.cjs | 受控样本 28 项通过 | T57/green-midscene.txt |
| 写入防重 | node --test | 真实守卫及离线回执 | T57/node-final.txt |
| 两路读值与独立重开 | pytest | 按逐项原始结果核实 | T57/pytest-final.txt |
| 变更记录 | validate_create_skill.py --require-change-records | 保留候选检查输出 | T57/ui-test.txt |

## Safety And Privacy

仅隔离离线材料，增量扫描见 T57/scan.txt。原始业务证据留项目内。

## Risks And Follow-up

页面与模型实测由主代理串行调度。未外发、未安装、未申请宿主晋升。当前结果不代替真实验收。

Refs: #197
