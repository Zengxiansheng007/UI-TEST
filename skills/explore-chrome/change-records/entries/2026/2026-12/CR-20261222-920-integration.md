# CR-20261222-920 - 核准拒绝状态字段与新反馈，区分只读快照和业务写入

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | references-and-assets, scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | f032041 |
| Author | Codex |

## Summary

核准拒绝状态字段与新反馈，区分只读快照和业务写入

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md, scripts/publish.py, scripts/semantic.cjs, scripts/step_actions.cjs, tests/semantic_identity.test.cjs, tests/test_native_effects.py, tests/test_write_chain.py | 探索交付 | 核准拒绝状态字段与新反馈，区分只读快照和业务写入 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

拒绝时校验完整行、区域、弹窗、批准的状态字段及基线，不以编号不变证明无效果。旧同名提示不唯一时不认新受理。历史格式只允许密封原件核对，新接续核实同一对象并独立保留辅助项。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 5 个新反例先复现。46 项 Node 与 24 项 Python 及旧格式定向核验通过，辅助项的两条跨包测试依赖共同验证。 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
