# CR-20261222-874 - 按原稿判断唯一必验整页是否充分

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 · #165 |
| Baseline | 12c9b5a + 1da3c13 + efd51ed |
| Author | Codex |

## Summary

按原稿判断唯一必验整页是否充分

## Context And Problem

辅助图采集失败会误停已确认步骤，而唯一必验原图缺失时单凭读值又可能误判通过。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/execution-report/scripts/four_results.py, skills/execution-report/scripts/page_proof.py, skills/execution-report/tests/test_four_results.py | 探索交付 | 按原稿判断唯一必验整页是否充分 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

逐项读值独立保留，原时点必验整页缺失时整例不补判，排除定位视口、失配补拍或事后重访。辅助图缺口仍归入报告质量。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | test_four_results.py、test_page_evidence.py、test_business_step.py、test_revisit.py。仅离线合成回归，分组结果见本地 checks/165 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #165
