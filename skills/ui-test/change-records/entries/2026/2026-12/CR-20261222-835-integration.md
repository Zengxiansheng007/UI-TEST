# CR-20261222-835 - 重发 Chrome 封存回执时补齐四项摘要

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | a2c767a |
| Author | Codex |

## Summary

重发 Chrome 封存回执时补齐四项摘要

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/test_original_requirements.py | 探索交付 | 重发 Chrome 封存回执时补齐四项摘要 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

从既有受信观察和复核状态读取新版摘要，并和原报告、运行目录对照。旧版不推导新版通过，不重新派发。原件和报告字节不改变。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | 同一候选 48 项封存兼容回归通过。对一份真实未派发和两份真实完成回执核对摘要及操作前后文件哈希。未调用额外网页动作。 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
