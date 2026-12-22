# CR-20261222-825 - 交互只读步骤按实际原生核验核对模型许可

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 #159 |
| Baseline | 12c9b5a + 1da3c13 |
| Author | Codex |

## Summary

交互只读步骤按实际原生核验核对模型许可

## Context And Problem

Midscene 需按同版原稿观察和判断。不得因只读省略授权，也不能用辅助回读替代原生证据。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/workflow.py, scripts/interactive.cjs, tests/test_attempt_binding.py, tests/interactive.test.cjs | 探索交付 | 交互只读步骤按实际原生核验核对模型许可 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

1.3 交互步骤在模型核验前声明模型用途，不增加只读步骤的业务动作。核实非登录交互的实际命中，保留无模型登录和旧版授权。观察器测试从所选主套件装入。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | pytest skills/ui-test/tests/test_attempt_binding.py 及 node --test skills/ui-test/tests/interactive.test.cjs | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #159
