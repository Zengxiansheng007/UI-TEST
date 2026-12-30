# CR-20261213-513 - 两条探索路线按原步骤留存整页

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T13 |
| Baseline | 408dbd8668ad19da6d6a6c18b7f482cf8a40cdb7 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-513 |

## Summary

两条探索路线按原步骤留存整页

## Context And Problem

探索交付仅有视口或缺图，纯读与停点不能逐步核对整页。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md、scripts/chrome_page.cjs、scripts/chrome_pages.cjs、scripts/chrome_step.cjs、scripts/page_evidence.cjs、scripts/publish.py、tests/chrome_capture.test.cjs、tests/page_faults.test.cjs | T13 | 两条探索路线按原步骤留存整页 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

按原步骤保留本地脱敏整页及独立定位视口。提交前、操作返回、最终读值、失败和获准滚动分别绑定同一对象与时点。报告按尝试核对回执和缺图，保留原判。

首版在带原生滚动条的页面把视口外框误当作文档宽度。复验按滚动文档、客户区及设备像素比检查，截图时额外隐藏敏感字段内容以保护重新排版的遮罩边缘。原始 MCP 定位文件与报告里的本地脱敏视口分开留存。改动依据为隔离页首轮实际原图及同页读值。

## Impact Analysis

探索交付仅有视口或缺图，纯读与停点不能逐步核对整页。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | capture_page、chrome_capture、page_faults、test_page_evidence 及时间线和接手回归，详见 T13 本机验收。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T13 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T13 验证记录。

## Risks And Follow-up

本机合成材料，内容仍需看图核实。不表示模型验收或安装许可。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T13
