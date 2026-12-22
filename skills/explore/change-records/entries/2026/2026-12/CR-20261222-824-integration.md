# CR-20261222-824 - 按原稿执行并保留同页原生观察与断言

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | core-skill-md, references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 #159 |
| Baseline | 12c9b5a + 1da3c13 |
| Author | Codex |

## Summary

按原稿执行并保留同页原生观察与断言

## Context And Problem

Midscene 需按同版原稿观察和判断。不得因只读省略授权，也不能用辅助回读替代原生证据。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md, references/exploration-delivery.md, references/first-consent.md, scripts/native_results.cjs, page_actions.cjs, stage_monitor.cjs, interactive.cjs, model_destination.cjs, model_viewport.cjs, first_consent.cjs, attempt_binding.cjs, tests | 探索交付 | 按原稿执行并保留同页原生观察与断言 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

依据原稿逐项核对本次 SDK 观察、断言、操作凭据和同页身份。只读仍核实模型许可，原生证据与附加回读分开，未派发才允许获准的只读重定位。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test skills/explore/tests/native_results.test.cjs skills/explore/tests/stage_monitor.test.cjs 及受控 SDK 消息结构复核 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #159
