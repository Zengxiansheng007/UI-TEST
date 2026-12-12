# CR-20261213-417 - 批内原生确认

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UI-TEST #114 T17 |
| Baseline | 6024c72 |
| Author | Codex |
| Related Records | CR-20261213-405, CR-20261213-407, CR-20261213-410 |

## Summary

批内原生确认

## Context And Problem

弹框打开时重复读取文档，导致匹配的确认也无法处理。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/chrome_batch.cjs、scripts/chrome_window.cjs、tests/chrome_batch.test.cjs | Chrome 探索 | 批内原生确认 |

## Decision And Alternatives

复用原页面绑定、计划摘要和写入次数登记。不得依赖列表序号或绕过确认。

## Detailed Change

原生弹框期间保留已批准计划、页面编号、浏览器目标、地址与窗口校验。只由 Chrome 执行器在原触发步骤核对弹框类型、消息和处理许可后处理一次。弹框关闭后重新读取同页状态。

## Impact Analysis

沿用原步骤与同一尝试。写入结果未知或权限变化时停止，不重提。原始观察、复核和 P1 保留各自职责。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原生弹框 | 批次只读预检与真实 MCP | 修前失败、修后两项均通过 | T17 probe01 与 probe02 |
| 换序及写入 | pytest test_write_chain.py 与 node --test | 通过 | T17 red-row.log 与 green-row.log |
| 复核日报 | pytest test_daily_chrome_groups.py | 通过 | T17 report-red.log 与 report-green.log |
| 联验 | Chrome MCP 和 Playwright | 通过 | T17 本地验收记录 |
| 包校验 | validate_create_skill.py skills/ui-test --require-change-records | 通过 | T17 包校验记录 |

## Safety And Privacy

仅限隔离合成页面。本次差异未检出敏感信息。

## Risks And Follow-up

本地候选。未调用外部模型、真实业务或全局安装。原生弹框依赖宿主能提供结构化弹框信息。

Refs: UI-TEST #114 T17, N01, N03, N06, N11, N18.
