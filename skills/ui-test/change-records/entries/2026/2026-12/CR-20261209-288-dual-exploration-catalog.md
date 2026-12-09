# CR-20261209-288 · 双路线探索目录

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation |
| Source | [UI-TEST #88](https://github.com/Zengxiansheng007/UI-TEST/issues/88) |
| Baseline | `c2dcd4d687dc61ac67f559b87d03d3f816ef0f05` |
| Author | Codex |

## Summary

统一离线探索目录并保留按实际执行方式和原始运行身份回查的入口。

## Context And Problem

两条路线已有各自的原始阶段记录，需要通过同一个探索类别读取并精确追溯来源。

## Sections Changed

阶段路径和来源读取，以及共用目录和保留规则的入口回归。

## Decision And Alternatives

保持原始阶段身份和目录，正式运行按显式探索运行号解析两条路线。两份原件的用例、分支和尝试要一致，正式报告才生成对应链接。

## Impact Analysis

现有阶段号和项目相对引用继续参与回查。正式 Playwright 阶段继续独立登记。

## Validation Evidence

用真实 Chrome 与历史 Midscene 原件副本核对目录、查询和哈希。两用例输出、Chrome 到正式报告的分支和尝试链接、交错路线及保留次数由隔离回归覆盖。真实页面新跑留给 #92。

## Safety And Privacy

验证只读原始业务证据，生成工作仅发生在隔离副本。本次未修改或发布真实项目数据。

## Risks And Follow-up

真实同条件双路线验收留给 #92。已迁移的历史报告可能记录旧的绝对截图或回放位置。
