# CR-20261214-537 - 两条探索路线逐时点保留已确认 POC 的业务原件

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T37 |
| Baseline | 3a32228b9f4dbc5e5de52ebd60075deecab5663d |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-537 |

## Summary

两条探索路线逐时点保留已确认 POC 的业务原件

## Context And Problem

标准入口拒绝获准的测试项目，批次遗漏嵌套范围，页面遮罩和提示截断导致人员及反馈原件不完整。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md、scripts/chrome_page.cjs、scripts/chrome_pages.cjs、scripts/chrome_step.cjs、scripts/feedback.cjs、scripts/feedback.py、scripts/monitoring.py、scripts/publish.py、scripts/revisit.cjs、tests/feedback.test.cjs、tests/test_feedback.py | T37 | 两条探索路线逐时点保留已确认 POC 的业务原件 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

核对逐票项目、原批准与当前业务画面。标准及交互采集保留业务原值和长提示，视口、整页、只读补图和缺口单列。发现凭据或项目变化即停。

## Impact Analysis

标准入口拒绝获准的测试项目，批次遗漏嵌套范围，页面遮罩和提示截断导致人员及反馈原件不完整。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_standard_originals.py、feedback.test.cjs 与 test_feedback.py 覆盖授权、采集和反馈。隔离双路线各 7 步含预设失败。T37 验收与受控原始日志分列。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T37 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T37 验证记录。

## Risks And Follow-up

项目适配器仍负责认证隔离与视觉核查。测试仅用本机样本、官方浏览器工具与受控模型替身。独立双审、真实业务、全局安装另验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T37
