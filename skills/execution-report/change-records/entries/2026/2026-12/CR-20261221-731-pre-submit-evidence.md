# CR-20261221-731 - 区分提交前表单和提交结果

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff / references-and-assets |
| Source | #117 规范复核 R1 |
| Baseline | business_review.py 41e9b49a353a43dc |
| Author | Codex |
| Related Records | CR-20261221-730 |

## Summary

提交前表单与操作前图片可以协助辨认现场。不能单独凭这些图片对操作后的结果判通过或失败。

## Context And Problem

提交前表单有专门的 pre_submit 点位，原先未纳入前置画面检查。按文件名引用或合并引用 images 都会出现误判。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/business_review.py | validate_opinion | 提交前图片仅用于核实写前状态 |
| references/business-review.md | 首轮判断 | 写明证据边界 |
| tests/test_business_review.py | 审阅 | 正反例 |

## Decision And Alternatives

保留原图和引用，按点位及证据用途区分证明力。语义由独立审阅者核实。

## Detailed Change

辅助证据可引用来说明缺口。明确结论另需有效业务读值或可作为结果依据的图。已有封存材料只在原始字节和摘要一致时读取。

## Impact Analysis

仅调整独立复核对提交前图片用途的核验。采集、业务写入和 V5 结构维持原行为。

## Validation Evidence

| 项目 | 方法 | 结果 | 证据 |
|---|---|---|---|
| 复现 | test_result_requires_more_than_context_pictures | 修复前一例失败、五例通过 | red.log |
| 修复 | 同组回归 | 六例通过 | green.log |
| 扩展 | 业务与格式复核、对照、补拍和引用 | 97 通过 | regression2.log |

## Safety And Privacy

仅用合成数据。无外发，不变更历史原件或审批状态。

## Risks And Follow-up

通过程序检查仅说明引用类型合格。真实图片与业务目标是否一致仍需独立复核。

Refs: #117 / #140 / #141
