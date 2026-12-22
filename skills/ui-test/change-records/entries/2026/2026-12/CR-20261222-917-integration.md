# CR-20261222-917 - 在首次实际交互动作前传递本步原稿的变化要求

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #117 v1.3、#159 原生读值评审 |
| Baseline | 4801a6826255e4750042cc9d7203d7036e4413ca |
| Author | Codex |

## Summary

在首次实际交互动作前传递本步原稿的变化要求

## Context And Problem

字段已按原稿改变且原生动作完成时，旧实现仍因缺少操作前读值而阻塞。失败样本见 checks/midchange/red.log。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs, scripts/interactive_native.cjs, tests/native_interactive.test.cjs | 探索交付 | 在首次实际交互动作前传递本步原稿的变化要求 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

仅 Midscene 原稿业务项明确要求变化时，首个未跳过的动作前通过现有许可和页面校验绑定基线，随同一步的最终核验消费一次。普通读值、凭据入口及 Chrome 不引入新模型调用。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | Node 离线单元测试，详见开发工作区 checks/midchange 下 test1.log、native.log、stage.log | 四文件回归 54 项通过，最终定向原生与交互 15 项、计划入口 1 项通过 | 受控 SDK 结构样本，未调用真实模型或操作浏览器 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。本次增量敏感字段扫描无命中，结果见 checks/midchange/scan.log。

## Risks And Follow-up

本次范围限于离线测试，未执行真实模型、浏览器、业务写入或安装。历史观察不得追认为新执行。

Refs: #117, #159
