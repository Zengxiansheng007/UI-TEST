# CR-20261221-730 - 区分辅助图片和业务结果证据

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff / references-and-assets |
| Source | #117 规范复核 R1 |
| Baseline | business_review.py 4ef16ed2eb3b0b4c |
| Author | Codex |
| Related Records | CR-20261220-117 |

## Summary

定位图、操作前图片、标记为辅助的图片和仅视口图片可以协助辨认现场。不能单独凭这些图片对操作后的结果判通过或失败。

## Context And Problem

复判输入遗漏图片用途，校验器将全部有文件的引用当作直接证据。按文件名引用或合并引用 images 都会出现误判。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/daily_images.py | 索引 | 保留辅助用途 |
| scripts/business_review.py | snapshot 和 validate_opinion | 传递点位并区分辅助证据 |
| references/business-review.md | 首轮判断 | 写明证据边界 |
| tests/test_business_review.py | 审阅 | 正反例 |

## Decision And Alternatives

保留原图和引用，按点位及证据用途区分证明力。语义由独立审阅者核实。

## Detailed Change

辅助证据可引用来说明缺口。明确结论另需有效业务读值或可作为结果依据的图。已有封存材料只在原始字节和摘要一致时读取。

## Impact Analysis

仅调整报告索引与独立复核材料。采集、业务写入和 V5 结构维持原行为。

## Validation Evidence

| 项目 | 方法 | 结果 | 证据 |
|---|---|---|---|
| 复现 | test_result_requires_more_than_context_pictures | 修复前四例失败、一例通过 | red.log |
| 修复 | 同组回归 | 五例通过 | green.log |
| 扩展 | 业务与格式复核、对照、补拍和引用 | 初次收集缺少测试导入路径，补齐既有路径后 96 通过 | regression.log 和 regression2.log |

## Safety And Privacy

仅用合成数据。无外发，不变更历史原件或审批状态。

## Risks And Follow-up

通过程序检查仅说明引用类型合格。真实图片与业务目标是否一致仍需独立复核。

Refs: #117 / #140 / #141
