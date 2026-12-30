# CR-20261213-518 - 独立格式复核与原件修正复查

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / references-and-assets / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T18 |
| Baseline | 12aee337a6625dc36da62a4f529f068a40024c43 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-518 |

## Summary

独立格式复核与原件修正复查

## Context And Problem

业务交接已绑定版本，但没有实际页面和原图的独立格式交接、受影响范围及修正复查。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/appearance-review.md、references/appearance-task.md、scripts/__init__.py、scripts/appearance_review.py、tests/test_appearance_review.py | T18 | 独立格式复核与原件修正复查 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

交付时向独立格式代理提供同版正文、摘要、时间线和原图索引。按每个锚点核对原序与覆盖，区分呈现问题、原件缺口和未查。仅对原件可核对的呈现意见重新生成离线副本，关联前版意见并重新复核。

## Follow-up after the first independent read

首轮实际材料中，代理核对了文件内容与查看器滚动范围，遗漏渲染后丢失的画面。原始答复和当时的通过状态保持不变。程序在同版清单附带完整审阅任务，逐图核实原文件和放大查看器两处的上部及下部观察与实际对照，缺项与明显参数占位计为未查。保持统一报告版本，另绑定任务版本和输入摘要。旧意见仅供查阅。程序不能自行证明代理所述画面属实。

## Impact Analysis

业务交接已绑定版本，但没有实际页面和原图的独立格式交接、受影响范围及修正复查。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_appearance_review.py、业务复判、页面整图和时间线隔离回归，真实交付复核按 T18 分票记录。 |
| 结构与记录 | validate_create_skill.py skills/execution-report --require-change-records | 见分票验收 | T18 结构验证日志 |
| 漏检修正 | test_appearance_review.py 及隔离首轮原答复复现 | 旧输入缺少实际画面时列未查 | T18 复现、定向回归及独立复验分开记录 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T18 验证记录。

## Risks And Follow-up

宿主负责真实身份、权限和独立调度。程序验证交接、覆盖及版本，不自行证明看图或判读正确。未授权业务操作、模型调用或全局安装。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T18
