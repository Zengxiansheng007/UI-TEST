# CR-20261229-199 - 暂缓争议保留同版独立意见

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff / references-and-assets |
| Source | UI-TEST #117 v1.4，#199 T59，N17 与阶段报告需求 R22 |
| Baseline | 010686b66c8e35b49e93590646335cf8c4ec7aff |
| Author | Codex |
| Related Records | CR-20261224-166 |

## Summary

用户只暂缓独立复判争议时，保留同版意见与待审项。正式报告照常以当次 V5 为准。

## Context And Problem

旧版把每次答复计入报告材料版本，又将答复编号计入步骤摘要。暂缓后正文和证据未变，两种独立意见却同时失效。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/review_panel.py、scripts/review_scope.py | 报告及步骤摘要 | 共用材料答复筛选 |
| scripts/business_review.py | 旧版查阅 | 仅在完整旧摘要和原意见匹配时按原版查回 |
| references/review-progress.md | 查阅 | 区分待审争议与缺少角色 |
| tests/test_dual_review.py | 受控样本 | 暂缓、重开、改判和材料变化 |

## Decision And Alternatives

沿用原收件与答复接口。答复修订号仍用于拒绝过期提交，材料版本只反映受审内容。保留旧报告原字节，禁止回填代理意见。

## Detailed Change

仅 defer 且 revise=false 保留材料版本。新答复保留原文和统计。业务争议仍待审，原判和已收意见继续显示。旧版先按封存版本核对，若无对应新意见，再对照完整历史摘要及去除暂缓后重算的原件版本。

## Impact Analysis

正式改判后仍双检，探索按步骤核对范围，补图及正文变化继续影响材料版本。旧 HTML 的原始提示保留，查回使用所选套件的只读接口。

## Validation Evidence

受控测试和包检查见本机 checks/T59/pending，red-pair.txt 保留三项版本断言失败，targeted.txt 记录定向复测。包结构、变更记录和敏感项检查分别见 skill.txt、records.txt、scan.txt。上述合成意见只验证接口与状态。

## Safety And Privacy

仅使用隔离样本，无外部调用、浏览器动作或业务重试。未改历史意见、用户答复或正式执行结果。

## Risks And Follow-up

宿主派发与独立性仍需原始凭据。实际交付副本由集成验收另行核实，不将受控样本计为现场验收。
