# CR-20261214-520 - 同一运行的日常重建、离线复核与原件查回

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T20 |
| Baseline | b954ae679d6e0510ab7075c71cde8834850b1741 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-520 |

## Summary

同一运行的日常重建、离线复核与原件查回

## Context And Problem

补拍、历史摘要及搬移图片缺少同链接重建和单文件独立校验。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、scripts/__init__.py、scripts/daily_lifecycle.py、scripts/dual_review.py、scripts/module_report.py、scripts/observations.py、scripts/portable_report.py、scripts/portable_review.py、scripts/review_repairs.py、scripts/review_report.py、scripts/stage_report.py、tests/test_report_lifecycle.py | T20 | 同一运行的日常重建、离线复核与原件查回 |
| scripts/daily_lifecycle.py、scripts/acceptance.py、scripts/review_panel.py、scripts/portable_review.py、tests/test_review_display.py | 复核反馈 | 修订区脱离深色页眉，原异常与业务复判裁决分别计数。 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

核对原运行、回执和原图。重建保留旧版及决定，预期修订单列。按同版复用业务意见，导出件独立核验。

独立复查补充，基线 57a4b638e838dafc238bee6f40550c26e1016897。修订区使用正文前景色，按序记录原预期、复核预期、依据和旧版本引用。原步骤标注执行原判，并展示本版复核预期和双向定位。导出时按历史记录分别说明原异常答复与业务复判裁决，不更新已发文件或判定。

## Impact Analysis

补拍、历史摘要及搬移图片缺少同链接重建和单文件独立校验。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_report_lifecycle.py、test_portable_report.py；本机隔离样本核对历史摘要、补拍与负例。 |
| 结构与记录 | validate_create_skill.py skills/execution-report --require-change-records | 见分票验收 | T20 结构验证日志 |

test_review_display.py 两项先失败后通过。隔离旧版日常报告重新导出后，原异常答复与复判裁决分别为 0、1。对修订日常版与单文件副本离线打开并实测前景、背景、步骤及往返定位。真实新版双检由独立上下文办理。

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T20 验证记录。

## Risks And Follow-up

只在本地合成副本验证。真实审阅、授权和安装由宿主独立核实。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T20
