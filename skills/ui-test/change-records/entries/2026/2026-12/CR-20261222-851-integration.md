# CR-20261222-851 - 写入跨运行防重与同路线删除核验

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #117 v1.3，T44 / #162 |
| Baseline | 1712ed1 |
| Author | Codex |

## Summary

写入跨运行防重与同路线删除核验

## Context And Problem

跨运行号与执行路线可能重复派发，页面成功也可能掩盖未核实写入。核实删除还需排除旧提示及筛选或分页造成的假空。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md, scripts/durable_readback.cjs, scripts/interactive.cjs, scripts/observer/linked_recovery.cjs, scripts/ui_test_core/interactive_flow.py, scripts/ui_test_core/interactive_projection.py, tests/interactive.test.cjs, tests/interactive_resume.test.cjs, tests/readback_guard.test.cjs, tests/test_readback_replay.py, tests/write_reconciliation.test.cjs | 探索交付 | 写入跨运行防重与同路线删除核验 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

保留原有自动保存、身份与批准核对。增加交互与关联派发的跨运行防重。删除独立核实明确新提示、原对象、同路线回执、查询完成、筛选、逐页标识及同名对照。回读缺证时拒绝补判。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test tests/interactive.test.cjs tests/readback_guard.test.cjs tests/write_reconciliation.test.cjs 和 pytest tests/test_readback_replay.py tests/test_interactive.py | 见本地候选检查记录 | 离线合成样本，未执行真实业务 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #162
