# CR-20261222-801 - 统一主入口与同版用例适配

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | core-skill-md, references-and-assets, scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 050f867 + 65d4bdb |
| Author | Codex |

## Summary

统一主入口与同版用例适配

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、case-result-delivery.md、case_results.py、case_delivery.py | 探索交付 | 统一主入口与同版用例适配 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

保留动态对象和关联调用，按照冻结的用例计划验证来源及逐项证据，登记后交由受信任适配层索引。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | pytest test_packet_validator.py、test_linked_batch.py | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
