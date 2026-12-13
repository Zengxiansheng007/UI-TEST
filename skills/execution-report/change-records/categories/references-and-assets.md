# References and assets

## Purpose

Track changes to offline presentation and reader interaction.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-516 | references-and-assets | changed | 按原时间线筛选业务步骤和查回阶段证据 | applied |


## Detailed Records

### CR-20261213-516 - 按原时间线筛选业务步骤和查回阶段证据

- Section changed: references-and-assets
- Before: 用例分段展示会把接续步骤排在关联审批之前，无法按原顺序筛选，缺少统一的待校验与来源概览。
- After: 从同一批次索引核对原步骤与尝试。按实际序号渲染唯一正文，保留调用、返回、未执行项及历史缺口。离线切换用例和尝试，问题跳转自动显示目标。原件区保留停点、版本与步骤入口。
- Why: Web 探索执行一致性与阶段报告 T16
- Impact: 既有运行原件保留。本地隔离证据。实际双路线、两项独立校验与安装另验。
- Validation: test_timeline 通过。标准交付离线检查覆盖完整与中断批次、历史无回执、窄屏和跨例跳转。另运行原报告、复核、登记及监测回归。
- Detail record: [CR-20261213-516](../entries/2026/2026-12/CR-20261213-516-web-consistency.md)
