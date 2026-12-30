# CR-20261215-719 - 在模型切换被拒后保留首个撤销停点

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation / safety-and-governance / references-and-assets / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 #139 / #145 / #151 |
| Baseline | 76c73432290eced569cf4a5ff967a47d4d358447 |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-719 |

## Summary

在模型切换被拒后保留首个撤销停点

## Context And Problem

模型传输已记切换撤销，步骤收尾未共享该拒绝，又用默认 action 重复记录。实际主请求返回 503，备用和页面业务均未发生。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/page_actions.cjs、tests/model_destination.test.cjs | #139 / #145 / #151 | 在模型切换被拒后保留首个撤销停点 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

步骤只复用当前模型出口已经确认的撤销拒绝，停止采集，保留已派发的 SDK 调用、主请求结果与独立恢复检查。未拒绝的步骤继续复核实时许可，其他模型错误不代表撤销。

## Impact Analysis

模型传输已记切换撤销，步骤收尾未共享该拒绝，又用默认 action 重复记录。实际主请求返回 503，备用和页面业务均未发生。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | node --test --test-concurrency=1，model_destination、model_viewport、capture_page、page_actions、stage_monitor、linked_stage 六文件逐一执行 94 项通过。回环切换拒绝时主请求 1、备用和写入 0，保留缺图原因，无新增业务回读、截图或重试。正常切换主备各 1、写入 1。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | #139 / #145 / #151 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 #139 / #145 / #151 验证记录。

## Risks And Follow-up

离线合成页面和 SDK，接收端为本机回环。完整统一命令、实际 PR、独立宿主、真实项目和模型另验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #139 / #145 / #151
