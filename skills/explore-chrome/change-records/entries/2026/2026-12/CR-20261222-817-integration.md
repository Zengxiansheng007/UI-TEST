# CR-20261222-817 - 执行前保留原稿要求，封存部分实值

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | b051af3 |
| Author | Codex |

## Summary

执行前保留原稿要求，封存部分实值

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/publish.py、tests/test_chrome_progress.py | 探索交付 | 执行前保留原稿要求，封存部分实值 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

从已批准文件传递原要求，逐项验证已取得的证据。缺项不改写回执、不借用其他项实值，按实际采集范围说明缺图原因。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | pytest test_chrome_progress.py、test_original_requirements.py | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
