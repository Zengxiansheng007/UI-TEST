# CR-20261228-997 - 保留同路线接续前段的原始停点

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff, safety-and-governance |
| Source | #117 v1.4 W033、#197 AC1、AC3、AC5 |
| Baseline | 222260b72582c3cd27f9d96c2590fceb7b4255f1 |
| Author | Codex |
| Related Records | CR-20261228-957 |

## Summary

查询前段时保留中断及当时的写入，续段另查累计事实。

## Context And Problem

同一任务的后段写入通过回执核实后，原查询对所有新出现的运行号都标记了代办。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/task_progress.py | related_effects | 逐段核实完整前缀、停点、执行者与版本。 |
| tests/test_task_actor.py | 双路线 | 受控接续和独立运行的正反对照。 |
| references/interactive-exploration.md | 原段查询 | 区分原时点与续段累计结果。 |
| tests/isolated.json（仓库根） | linked | 纳入代办与接续回归。 |

## Decision And Alternatives

只凭运行号或执行器均无法区分代办与接续。沿用已封存的任务、原必验计划、各段计划摘要和原始回执。

## Detailed Change

原段与后段分别从封存资料核实。先核真实账号、对象、动作和写入，再比较全部前段。换候选、错归属及断链不能获得接续豁免。后段效果未知时保留实际执行者、占用与停止依赖的原判。

## Impact Analysis

只影响查询和重开所见归属。保留旧结构、防重计数、运行号、原报告与登记，不生成新许可。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 缺陷复现 | 原件查询及合成测试 | 前段误标，两路合成失败 | 197-lineage/red-original.log、red-tests.txt、red-unknown.txt |
| 原件查回 | check197-actor.py | 八个运行和两组交叉代办只读通过 | 197-lineage/final/green-original.log、runtime-final/result.json |
| 隔离回归 | run_isolated.run，linked | test_task_actor.py 九项通过 | 197-lineage/final/test_task_actor.py.json |
| 包结构 | validate_create_skill.py --require-change-records | 候选结果见本地记录 | 197-lineage/final/skill.txt |

## Safety And Privacy

仅查现有交付与合成样本，不发起业务或模型调用。增量敏感项扫描见 197-lineage/final/scan.txt。

## Risks And Follow-up

多段变体使用受控投影。未重新执行浏览器操作。全仓检查、真实执行器和整票验收由集成阶段另核。

Refs: #197 AC1、AC3、AC5
