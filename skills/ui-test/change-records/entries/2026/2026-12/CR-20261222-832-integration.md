# CR-20261222-832 - 批次交接项目根并由主套件提供共享观察

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #160 的兼容决策 |
| Baseline | 12c9b5a + efd51ed |
| Author | Codex |

## Summary

批次交接项目根并由主套件提供共享观察

## Context And Problem

原先 Chrome 计划要求预填选择器并依赖另一条探索路线的共享脚本。普通计划与交互需要按当前页面选择对象，以新的实际状态逐项判断。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/{chrome_window,chrome_batch}.cjs, scripts/ui_test_core/workflow.py, scripts/observer/{step_observation,continuation_window}.cjs, tests/chrome_batch.test.cjs | 探索交付 | 批次交接项目根并由主套件提供共享观察 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

Chrome 批次按本阶段授权执行，不加载另一条探索路线。原生观察以项目根保存逐项引用。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test skills/ui-test/tests/chrome_batch.test.cjs, pytest skills/ui-test/tests/test_chrome_batch.py | 受控回归详见 #160 的 node.log 和 python.log | 受控样本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #160
