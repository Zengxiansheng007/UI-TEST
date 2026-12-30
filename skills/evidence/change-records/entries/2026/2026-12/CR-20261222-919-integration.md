# CR-20261222-919 - 区分计划快照调用与历史零计数

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | evidence |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 4801a68 |
| Author | Codex |

## Summary

区分计划快照调用与历史零计数

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/__init__.py, tests/test_evidence_entry.py | 探索交付 | 区分计划快照调用与历史零计数 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

新版计划中指定的快照调用计一次，保留旧原生读取零派发与无显式计数的存量格式。校验读取来源、同页身份、调用与合计，不增加写入次数。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 取证入口 5 项通过，含旧版、新版和反例 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
