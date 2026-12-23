# CR-20261224-726 - Chrome 同页身份与快照断言分别核对

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | references-and-assets |
| Source | #170 T52 所选套件导航检查 |
| Baseline | f052977d94c6cf66ee70ea57dd7fb9988c6a695f |
| Author | Codex |
| Related Records | CR-20261224-724, CR-20261224-725 |

## Summary

Chrome 同页身份与快照断言分别核对。

## Context And Problem

特殊入口只列共享模块，另一处只列兼容路径，未说明两者提供同一观察函数。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md | 入口与职责 | 列明主模块及兼容导出。官方 MCP 执行，Codex 断言当前快照，旧计划所需观察保持。 |

## Decision And Alternatives

沿用当前计划和交互入口。兼容模块仍指向主包同一函数，无须复制执行器或移除旧检查。

## Detailed Change

列明主模块及兼容导出。官方 MCP 执行，Codex 断言当前快照，旧计划所需观察保持。

## Impact Analysis

影响按本轮路线选择入口时的判断。既有业务授权、正式执行及 V5、必须满足的原要求不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 入口 | pytest skills/ui-test/tests/test_exploration_navigation.py | 初次失败与定向修复结果独立保存 | checks/170/dev/nav-red.log 和 nav-green.log |
| 包与记录 | validate_create_skill.py --require-change-records | 逐包留存退出结果 | checks/170/dev/nav-explore-chrome.log |

## Safety And Privacy

仅离线读取合成目录与模块，无账号、客户数据及外部模型。新增行敏感字段扫描见 checks/170/dev/nav-scan.json。

## Risks And Follow-up

这次核对未运行真实业务或安装。新上下文独立核查和实际 PR 结果另记。

Refs: #117, #170
