# CR-20261222-833 - 沿用原观察和续窗入口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #160 的兼容决策 |
| Baseline | 12c9b5a + efd51ed |
| Author | Codex |

## Summary

沿用原观察和续窗入口

## Context And Problem

原先 Chrome 计划要求预填选择器并依赖另一条探索路线的共享脚本。普通计划与交互需要按当前页面选择对象，以新的实际状态逐项判断。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/{step_observation,continuation_window}.cjs | 探索交付 | 沿用原观察和续窗入口 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

共享脚本移至主套件，原路径兼容导出相同函数。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test skills/explore-chrome/tests/chrome_page.test.cjs, skills/ui-test/tests/chrome_batch.test.cjs | 受控回归详见 #160 的 node.log 和 python.log | 受控样本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #160
