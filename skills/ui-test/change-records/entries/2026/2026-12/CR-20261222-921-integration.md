# CR-20261222-921 - 核对原生只读计划调用数与辅助缺项后的批次接续

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | f032041 |
| Author | Codex |

## Summary

核对原生只读计划调用数与辅助缺项后的批次接续

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/chrome_batch.test.cjs | 探索交付 | 核对原生只读计划调用数与辅助缺项后的批次接续 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

按当前实际观察核对只读快照的调用计数。批次不因可选诊断缺失丢失已验证前置。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 46 项原生交接及快照回归通过。 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
