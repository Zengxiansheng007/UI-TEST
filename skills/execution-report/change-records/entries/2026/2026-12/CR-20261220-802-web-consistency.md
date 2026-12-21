# CR-20261220-802 - 按业务场景区分审查字段与原件缺失

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | references-and-assets / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261220-V12 T802 |
| Baseline | 3b91c4d + archived working tree eb963ccc8f70 |
| Author | Codex |
| Related Records | 同批各包 CR-20261220-802 |

## Summary

按业务场景区分审查字段与原件缺失

## Context And Problem

通用格式和业务复核固定要求审核人与接收人。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/business-review.md、references/appearance-review.md | T802 | 按业务场景区分审查字段与原件缺失 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

按用例选择对象、身份、时间和跨端结果。保留原有任务交接判据，区分不适用和缺证。

## Impact Analysis

通用格式和业务复核固定要求审核人与接收人。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | scenario_check.py：调整前未通过，两份指南调整后均通过。 |
| 结构与记录 | validate_create_skill.py skills/execution-report --require-change-records | 见分票验收 | T802 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T802 验证记录。

## Risks And Follow-up

隔离验证。实际项目执行、分发与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261220-V12 T802
