# CR-20261213-516 - 按原时间线筛选业务步骤和查回阶段证据

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / references-and-assets / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T16 |
| Baseline | 96921659a3ae6117854efd89e2045b128bf92254 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-516 |

## Summary

按原时间线筛选业务步骤和查回阶段证据

## Context And Problem

用例分段展示会把接续步骤排在关联审批之前，无法按原顺序筛选，缺少统一的待校验与来源概览。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、assets/stage-report.css、assets/timeline.js、scripts/acceptance.py、scripts/coverage_view.py、scripts/observations.py、scripts/stage_footer.py、scripts/stage_report.py、scripts/timeline.py、tests/test_timeline.py | T16 | 按原时间线筛选业务步骤和查回阶段证据 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

从同一批次索引核对原步骤与尝试。按实际序号渲染唯一正文，保留调用、返回、未执行项及历史缺口。离线切换用例和尝试，问题跳转自动显示目标。原件区保留停点、版本与步骤入口。将迟到响应的原判、归属与观察窗口分开，保留停止依赖写入的事实。

## Impact Analysis

用例分段展示会把接续步骤排在关联审批之前，无法按原顺序筛选，缺少统一的待校验与来源概览。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 时间线与既有混批检查 11 项通过。标准交付离线检查覆盖完整与中断批次、历史无回执、窄屏和跨例跳转。另运行原报告、复核、登记及监测回归。 |
| 结构与记录 | validate_create_skill.py skills/execution-report --require-change-records | 见分票验收 | T16 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T16 验证记录。

## Risks And Follow-up

本地隔离证据。实际双路线、两项独立校验与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T16
