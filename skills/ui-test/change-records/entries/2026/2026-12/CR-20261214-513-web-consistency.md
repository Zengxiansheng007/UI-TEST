# CR-20261214-513 - 按写动作核对整页回执并保留各步可见内容

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T13 |
| Baseline | b2e08795e6f1f9755c41ceadbb48e6a4ed4ef4bc |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-513 |

## Summary

按写动作核对整页回执并保留各步可见内容

## Context And Problem

工具返回时可能尚无回执。通用图注导致跨步借图，空原因和换行改变了读者看到的内容。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md、references/reporting-and-promotion.md、scripts/interactive.cjs、scripts/interactive_monitor.cjs、scripts/ui_test_core/interactive_projection.py、tests/interactive.test.cjs、tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | T13 | 按写动作核对整页回执并保留各步可见内容 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

使用同页被动提示、写入标记、调用及取图时点，独立保留结果。无确认时说明缺口。按动作归组并保留原图索引，跨步复用需共同状态依据。省略空原因，读值与图注保留空白并转义。历史原件及封存字段不改。

## Impact Analysis

工具返回时可能尚无回执。通用图注导致跨步借图，空原因和换行改变了读者看到的内容。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地 T13 集成复审 b2e08795，交互等待、投影、标准反馈、登记重开、报告重建及格式对照。见该轮实施记录与对应日志。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T13 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T13 验证记录。

## Risks And Follow-up

仅隔离合成回归。真实执行、可读性和效果由现场另验，不改变写入许可。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T13
