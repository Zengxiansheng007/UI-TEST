# CR-20261222-804 - 核对异地副本的截图归属后重发封存报告

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | b051af3 |
| Author | Codex |

## Summary

核对异地副本的截图归属后重发封存报告

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/publish.py, tests/test_chrome_receipts.py | 探索交付 | 核对异地副本的截图归属后重发封存报告 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

仅在批准文件、原观察摘要、步骤身份、指针、截图相对位置和摘要、原截图回执及全部重建事实一致时允许替换比较所用的目录前缀。只读取副本内图片，不访问原盘。缺少原交付时拒绝重建，原件字节保持不变。

## Impact Analysis

仅影响已封存且携带图片的异地副本重发。首次发布、原目录重发、正式测试 V5 保留原流程。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | test_chrome_receipts.py 35 项通过，EA08 两路各三项历史反查及七组反例通过，动作增量 0 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。验证采用已有封存摘要与本地副本的一致性，不能证实一整套被同步替换的记录来自原执行者。

Refs: #117, #172, coedx-home#298
