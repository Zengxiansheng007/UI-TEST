# CR-20261222-861 - 两路原生结果按项核实身份与来源

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 12c9b5a |
| Author | Codex |

## Summary

两路原生结果按项核实身份与来源

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/ui-test/scripts/interactive_native.cjs, skills/ui-test/scripts/ui_test_core/interactive_native.py, skills/ui-test/scripts/ui_test_core/native_results.py, skills/ui-test/tests/native_interactive.test.cjs, skills/ui-test/tests/test_native_interactive.py, skills/ui-test/scripts/interactive.cjs, skills/ui-test/scripts/ui_test_core/case_results.py, skills/ui-test/scripts/ui_test_core/interactive_flow.py, skills/ui-test/scripts/ui_test_core/interactive_projection.py, skills/ui-test/scripts/ui_test_core/interactive_publish.py | 探索交付 | 两路原生结果按项核实身份与来源 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

交互路径在原计划内选择原生断言，保留写前保护，核实观察时间、原生工具、分支、对象、尝试和逐项事实。旧 Packet 保留原流程。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | test_native_interactive.py、test_interactive.py、native_interactive.test.cjs 与旧交互封存回归 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
