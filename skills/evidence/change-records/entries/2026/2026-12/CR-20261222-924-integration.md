# CR-20261222-924 - 明确只读原件兼容性的注释

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | evidence |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 76e7b7e |
| Author | Codex |

## Summary

明确只读原件兼容性的注释

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/__init__.py, tests/test_evidence_entry.py | 探索交付 | 明确只读原件兼容性的注释 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

按规范使用中文说明未返回、历史格式及业务结果的归属。校验逻辑未变。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 证据入口跨版本正反例通过。 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
