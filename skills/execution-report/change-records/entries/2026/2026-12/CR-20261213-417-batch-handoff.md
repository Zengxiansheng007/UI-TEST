# CR-20261213-417 - 复核后区分当前裁决与原始建议

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UI-TEST #114 T17 |
| Baseline | 6024c72 |
| Author | Codex |
| Related Records | CR-20261213-405, CR-20261213-407, CR-20261213-410 |

## Summary

复核后区分当前裁决与原始建议

## Context And Problem

当前裁决已生效，标题下仍直接显示原始待审建议。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/stage_report.py、tests/test_daily_chrome_groups.py | Chrome 探索 | 复核后区分当前裁决与原始建议 |

## Decision And Alternatives

复用原页面绑定、计划摘要和写入次数登记。不得依赖列表序号或绕过确认。

## Detailed Change

标题使用当前复核结论，步骤保留明确标注的原始建议。其他未决事项、独立失败与历史答复继续按原范围呈现。

## Impact Analysis

沿用原步骤与同一尝试。写入结果未知或权限变化时停止，不重提。原始观察、复核和 P1 保留各自职责。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原生弹框 | 批次只读预检与真实 MCP | 修前失败、修后两项均通过 | T17 probe01 与 probe02 |
| 换序及写入 | pytest test_write_chain.py 与 node --test | 通过 | T17 red-row.log 与 green-row.log |
| 复核日报 | pytest test_daily_chrome_groups.py | 通过 | T17 report-red.log 与 report-green.log |
| 联验 | Chrome MCP 和 Playwright | 通过 | T17 本地验收记录 |
| 包校验 | validate_create_skill.py skills/execution-report --require-change-records | 通过 | T17 包校验记录 |

## Safety And Privacy

仅限隔离合成页面。本次差异未检出敏感信息。

## Risks And Follow-up

本地候选。未调用外部模型、真实业务或全局安装。原生弹框依赖宿主能提供结构化弹框信息。

Refs: UI-TEST #114 T17, N01, N03, N06, N11, N18.
