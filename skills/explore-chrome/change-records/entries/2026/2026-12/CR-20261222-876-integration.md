# CR-20261222-876 - 按本次原生操作展示实际输入与无输入状态

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | be52b48 |
| Author | Codex |

## Summary

按本次原生操作展示实际输入与无输入状态

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/semantic.cjs, scripts/publish.py, tests/test_semantic.py, tests/semantic.test.cjs | 探索交付 | 按本次原生操作展示实际输入与无输入状态 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

对实际发送给官方工具的值、控件和回执共同取摘要，核对后供现有报告使用。新断言失败不篡改输入记录。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 输入缺失反例已复现，修复后 Node 30 项及 Python 56 项通过，含错配、缺口和旧格式。 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
