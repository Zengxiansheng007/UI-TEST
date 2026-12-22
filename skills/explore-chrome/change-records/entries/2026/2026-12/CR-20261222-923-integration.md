# CR-20261222-923 - 核对同一条记录中的合法状态值和迟到响应

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 76e7b7e |
| Author | Codex |

## Summary

核对同一条记录中的合法状态值和迟到响应

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md, scripts/publish.py, scripts/semantic.cjs, tests/test_attribution.py, tests/test_native_effects.py | 探索交付 | 核对同一条记录中的合法状态值和迟到响应 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

只排除以对象编号代替受控状态的证据。状态字段本身也出现在完整行时保留其基线。双行样本的迟到响应绑定到原记录。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 原拒绝反例可复现，修复后状态值正反、迟到响应、错请求、错对象与证据入口共 34 项回归。 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
