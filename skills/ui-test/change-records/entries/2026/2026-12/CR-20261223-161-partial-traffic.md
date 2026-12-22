# CR-20261223-161 - 交互脚本监听中断时保留独立请求窗口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 N03，#161 第三项 |
| Baseline | fc43456787362ea51554e1c80949b7ad156a7a75 |
| Author | Codex |

## Summary

交互脚本监听中断时保留独立请求窗口。

## Context And Problem

脚本监听初始化失败会把其内部网络监听一起标为不可用。即使独立请求监听已捕获失败请求，技术通道仍显示未观察，报告随之隐藏技术时间窗。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs | beginWindow.finish | 保留独立监听的有效部分 |
| tests/feedback_outcomes.test.cjs | 只读窗口 | 失败请求、静默、单监听及双监听中断 |

## Decision And Alternatives

使用既有监听状态及原事件，不另启监听，不新增任何请求或业务动作。

## Detailed Change

监听注册结果分别核对。独立请求监听仍在或已收到信号、请求和迟到回执时，保留部分覆盖与原事件。两个监听都不可用且没有事件才记未观察。无框架归属的请求不计入本页，也不改变监听注册事实。

## Impact Analysis

两路交互式共享此窗口。技术监测仍有缺口，必验仍记证据不足，辅助仍保留附注。计划式、正式 V5、已有封存结果及写入判断均未修改。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 反例和修复 | 在隔离工作树中运行 node skills/ui-test/tests/feedback_outcomes.test.cjs 和 node skills/ui-test/tests/interactive.test.cjs，均加离线限制。 | 原版错误显示 missing，修复后 5 项反馈及 31 项交互通过 | checks/161/continue 中的 red.log, no-frame-red.log, feedback-final.log, interactive-final.log |
| 敏感信息 | 核对变更行 | 合成事件，无凭据或客户原件 | checks/161/continue/scan.log |

## Safety And Privacy

仅在内存中触发受控事件。未调用浏览器、模型或接口，未扩大授权。

## Risks And Follow-up

本次仅离线验证。实际两路线、真实入口前向验证与长连接等流量的可见性须另验，未申请宿主晋级及安装。

Refs: #117, #161
