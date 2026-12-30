# CR-20261213-512 - 正式执行按步骤保留整页和现场时点

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T12 |
| Baseline | 8b886a30a7f89521fcfb2c6a8b51b5f3c099d0b9 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-512 |

## Summary

正式执行按步骤保留整页和现场时点

## Context And Problem

正式采集默认只留视口，视口外内容无法从原图查回。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/reporting-and-promotion.md、scripts/ui_test_core/stage_capture.py、tests/test_formal_pages.py | T12 | 正式执行按步骤保留整页和现场时点 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

在已授权的步骤上默认采集遮罩整页。按原步骤记录单独的采集时间和标识，可在同页确认唯一对象后补充滚动画面。读取器保留 V5 判定与原件，说明整页和待补依据。

## Impact Analysis

正式采集默认只留视口，视口外内容无法从原图查回。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_formal_pages.py、test_stage_capture.py、test_stage_report_images.py、test_stage_report_attempts.py、test_daily_images.py 及本地 V5 双例对照 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T12 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T12 验证记录。

## Risks And Follow-up

真实页面适读性仍需独立审阅。内层滚动只在调用方核实操作安全后使用。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T12
