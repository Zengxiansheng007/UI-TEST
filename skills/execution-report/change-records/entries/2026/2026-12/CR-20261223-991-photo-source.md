# CR-20261223-991 - 保留带图步骤的原稿来源并说明截图待补的统计范围

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | #165 规格复核与离线样本 |
| Baseline | 8f6c6849067b52e948d466cf36200931d9af4f17 |
| Author | Codex |
| Related Records | CR-20261223-990 |

## Summary

两路探索的图片来源和原稿来源分别显示。v1.3 区分原件标注缺图的步数和按整页证据待补的用例数。

## Context And Problem

步骤渲染循环将图片引用写到同名的原稿来源变量中。旧版带图步骤因此进入 v1.3 分支，失去通过、失败和未知标签。v1.3 的默认业务依据也可能被图片引用替代。

另一份样本的删除步骤留有四张图片，原件均无缺图标记，但即时回执与取图时段的重合未获核实。待补一例和零步标注缺图可以同时成立。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/stage_report.py | render_step、render_stage_html | 隔离图片来源，解释整页待补统计和零例限制 |
| scripts/four_results.py | assessment_html | 标明只统计原件标注缺图的步数 |
| tests/test_report_step_facts.py | 两路带图回归 | 旧版状态、原稿依据、时段缺口、原图缺失及零待补 |

## Decision And Alternatives

用图片专属局部变量保存索引标签。保留原有整页和回执时段判据，不将图片张数当作时段覆盖。零待补时保留质量待校验的状态。

## Detailed Change

两路旧版保持原执行状态。v1.3 使用原稿来源及原必验字段，图像索引保留单独引用。原件标注缺图只计有 missing_reason 的步骤，截图待补统计被标为整页待补的用例。

## Impact Analysis

仅更正展示和来源引用。v1.3 的步骤统计说明也用于登记查询。正式 V5、旧版统计、原始数据和所有计数保持原值。

## Validation Evidence

离线复验任务为“从原件重建报告，逐步核业务依据、截图与待补情况”。本地证据目录为 checks/accept-9c/label165-r2。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 带图回归 | pytest 旧版与 v1.3 | 8 项先失败后通过 | red-image.log、green-image.log |
| 计数口径 | pytest 缺图、时段及零例 | 新增 6 项先失败，连同来源对照共 14 项通过 | red-count.log、green-count.log |
| 关联验证 | pytest 步骤、业务、整页、便携、重访、时间线及正式批次 | 147 项通过，包含上述 14 项 | related.log |
| 离线入口 | ui_test_suite.py execution-report --observations | 两份原件、报告和摘要哈希未变，计数与已有判定相同。错步图拒绝并返回 E_STAGE_IMAGE_IDENTITY | SOLD-before.log、verify.log |
| 包结构及记录 | validate_create_skill.py 普通及 --require-change-records | 见候选验证输出 | package.log、records.log |

## Safety And Privacy

仅处理本地受控样本和指定离线原件。原图和私有数据不进入提交，新增行扫描见 scan.log。

## Risks And Follow-up

本次未运行浏览器、模型或真实业务，未变更安装。没有为补取即时回执再次执行操作。整票验收由集成方处理。

Refs: #117, #165
