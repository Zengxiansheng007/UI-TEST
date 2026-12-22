# CR-20261222-862 - 逐项采信本次原生断言并核对封存件

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 与 #172 的兼容决策 |
| Baseline | 12c9b5a |
| Author | Codex |

## Summary

逐项采信本次原生断言并核对封存件

## Context And Problem

合并两套调用约定后，保留同版用例和逐项读值的同时仍需支持普通 Packet、原执行器及已有运行记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/execution-report/tests/test_native_receipts.py, skills/execution-report/scripts/four_results.py, skills/execution-report/scripts/revisit_evidence.py | 探索交付 | 逐项采信本次原生断言并核对封存件 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

只有匹配本次计划、执行者、受信投影及逐项原件的读值才进入四项结果。缺项不得退回工具成功。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | test_native_receipts.py、test_four_results.py 和 test_case_result_seal.py | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #172, coedx-home#298
