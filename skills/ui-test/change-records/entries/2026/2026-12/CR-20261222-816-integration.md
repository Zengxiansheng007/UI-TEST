# CR-20261222-816 - 用已批准原稿和逐项事实判断业务覆盖

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | b051af3 |
| Author | Codex |

## Summary

用已批准原稿和逐项事实判断业务覆盖

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| case_results.py、case_delivery.py、workflow.py、test_original_requirements.py、case-result-delivery.md | 探索交付 | 用已批准原稿和逐项事实判断业务覆盖 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

独立保存必要预期、技术检查和可选诊断，验证同版原始材料与分支。主入口按原运行号返回有效四项结论，保持未知写入保护。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | pytest test_original_requirements.py 与同版双路预检反例 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
