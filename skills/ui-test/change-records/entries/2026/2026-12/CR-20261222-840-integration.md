# CR-20261222-840 - 同版用例默认使用两路原生绑定

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 220e7a6, coedx-home d5bbecd |
| Author | Codex |

## Summary

同版用例默认使用两路原生绑定

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/case-result-delivery.md | 探索交付 | 同版用例默认使用两路原生绑定 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

明确同版原生模式由适配层绑定元数据，宿主持有执行和阶段交付。旧字段回读按需使用，使用者和原稿要求的技术检查仍执行。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 适配层 7 项含旧版读值，新接口对实际两项预期逐项生成相同绑定。 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
