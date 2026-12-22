# CR-20261222-913 - 原始判据与回读逐层核对类型，区分原生辅助项缺口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 4801a68 |
| Author | Codex |

## Summary

原始判据与回读逐层核对类型，区分原生辅助项缺口

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/case_results.py, scripts/ui_test_core/native_results.py, tests/test_result_comparison.py | 探索交付 | 原始判据与回读逐层核对类型，区分原生辅助项缺口 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

原稿、生成计划、原始事实、回执及原生反查核对嵌套类型。非版本化步骤只有明确声明原生核验、原生执行方与技术或诊断类别时才允许辅助项单列未通过，继续校验实际值与来源。未获读值不能补造事实，业务项仍按原规则判定。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | PYTHONUTF8=1 pytest test_result_comparison.py test_semantic_identity.py test_original_requirements.py test_native_inputs.py test_case_result_seal.py | 修复前 30 项失败。补齐测试导入路径与子进程编码后 70 项通过 | 合成样本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。已检查增量，未发现敏感字段或私有地址。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #158, #117, #172, coedx-home#298
