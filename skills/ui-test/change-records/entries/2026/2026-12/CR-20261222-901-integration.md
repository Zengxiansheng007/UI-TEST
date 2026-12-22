# CR-20261222-901 - 保留原稿的整行、区域及验证条件

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 70f84da |
| Author | Codex |

## Summary

保留原稿的整行、区域及验证条件

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/case_results.py, scripts/ui_test_core/native_results.py, tests/test_semantic_identity.py | 探索交付 | 保留原稿的整行、区域及验证条件 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

原稿、生成的检查项与原生实测必须对应。阻止同值错行、错弹窗或去掉变更要求后过判。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 错行及嵌套框架反例先失败，修复后 34 项 Node 和 89 项 Python 检查通过 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
