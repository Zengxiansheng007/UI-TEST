# CR-20261223-989 - 在原步骤保留定位视口缺口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | #165 AC2、#161 AC3，离线监测回归失败 |
| Baseline | cdc05e2e5f218ec3ddbf017dae23a253b2310c1a |
| Author | Codex |
| Related Records | CR-20261223-965、CR-20261223-987 |

## Summary

Chrome 报告按原步骤展示宿主未能交付定位视口的原因。保留整页证据和独立的监测结论。

## Context And Problem

一次受控运行中同时缺失宿主视口和单独采集的整页。在有页级回执的步骤中，发布方将 MCP 视口标为 locator_only。已有同文缺口时不再重复填 viewport_gap。报告过滤定位原件时也跳过了该条文字。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/stage_report.py | viewport_gaps、render_step | 只在 Chrome 步骤技术详情列出缺口 |
| tests/test_report_step_facts.py | Chrome 交付 | 两种封存位置、去重、转义、定位原件与认证隔离 |

## Decision And Alternatives

按已有记录读文字，避免改写封存投影或把定位图加入截图索引。业务、监测及整页判定继续使用各自依据。

## Detailed Change

保留非空步骤原因，补入本步定位记录中的非空缺图原因，按出现顺序去重。登录和恢复步骤不读取定位缺口。文字沿用报告转义函数。

## Impact Analysis

Chrome 日常版重建及从正文生成的便携版可见缺口。未改动 Midscene、正式 V5、原图、复核材料或监测逻辑。历史封存数据不回填。

## Validation Evidence

本地证据根目录为 checks/accept-9c/fix165missing。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原失败与新边界 | pytest 单项复现 | 两项分别缺失原因 | red.log、red2.log |
| 定向回归 | pytest 原失败项、步骤证据和业务展示 | 73 项通过 | green.log |
| 关联范围 | pytest 监测、日常图、整页及便携 | 另 46 项通过，已单跑的原失败项不重复计数 | related.log |
| 入口与归属 | ui_test_suite.py execution-report | 重建成功，错步被拒，原步骤逐项核查通过 | runtime.log、verify.log |
| 包结构和记录 | validate_create_skill.py 普通及严格记录 | 两项均为 validated-candidate，无发现 | package.log、records.log |

## Safety And Privacy

仅使用隔离合成样本。原始定位画面、认证材料、历史证据及网络边界均未变动。新增行检查见 scan.log。

## Risks And Follow-up

这次回归只证明离线日常报告的缺口展示和相关兼容行为。真实工具与跨阶段整票验收由集成方另行办理。未做安装、推广、外部调用或发布。

Refs: #117, #161, #165
