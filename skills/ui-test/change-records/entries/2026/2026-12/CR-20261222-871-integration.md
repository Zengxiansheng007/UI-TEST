# CR-20261222-871 - 交互取图保留可核实的辅助故障

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance, references-and-assets |
| Source | UI-TEST #117 v1.3 · #165 |
| Baseline | 12c9b5a + 1da3c13 + efd51ed |
| Author | Codex |

## Summary

交互取图保留可核实的辅助故障

## Context And Problem

辅助图采集失败会误停已确认步骤，而唯一必验原图缺失时单凭读值又可能误判通过。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/ui-test/references/interactive-exploration.md, skills/ui-test/scripts/interactive.cjs, skills/ui-test/scripts/ui_test_core/interactive_projection.py, skills/ui-test/tests/interactive.test.cjs, skills/ui-test/tests/interactive_non_dispatch.cjs, skills/ui-test/tests/poc_sample.cjs, skills/ui-test/tests/test_interactive_publish.py, skills/ui-test/tests/test_poc_evidence.py | 探索交付 | 交互取图保留可核实的辅助故障 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

按原稿识别唯一必验整页。提交前和结果取图失败仍核当前许可、同文档、原时间和对象，允许安全继续，复核故障不能改写写入结果。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | test_interactive_publish.py、test_poc_evidence.py、interactive.test.cjs。仅离线合成回归，分组结果见本地 checks/165 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #165
