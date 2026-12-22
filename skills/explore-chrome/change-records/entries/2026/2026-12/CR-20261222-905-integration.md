# CR-20261222-905 - 重建未派发记录时保留原视口取证缺口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 70f84da |
| Author | Codex |

## Summary

重建未派发记录时保留原视口取证缺口

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/publish.py, tests/test_write_chain.py | 探索交付 | 重建未派发记录时保留原视口取证缺口 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

封存和同一回执的历史核验复用视口缺口投影，不借用后续页面，也不放松原件比对。未到达和确认未派发的步骤都由回执核实，只有新批准的一项进入计划。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 撤销与回滚两种保留后未派发路径、原件缺失、缺口被改、重复许可及无防重保护反例 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
