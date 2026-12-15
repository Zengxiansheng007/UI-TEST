# CR-20261213-503 - 交互式 Chrome 步骤沿用标准执行和来源核对

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / downstream-and-handoff / references-and-assets / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T03 |
| Baseline | 32e01ec701c1ea1283c8ec29fe77b2d334d9a32b |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-503 |

## Summary

交互式 Chrome 步骤沿用标准执行和来源核对

## Context And Problem

动态选择未接入原步骤执行。再次整理的观察材料可凭自述获得标准监测标记。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/p0-runtime.md、scripts/chrome_page.cjs、scripts/chrome_step.cjs、scripts/monitoring.py、scripts/publish.py、scripts/step_actions.cjs、tests/chain_sample.cjs、tests/feedback.test.cjs、tests/interactive.test.cjs、tests/read_fixture.cjs、tests/test_coverage.py、tests/test_delivery_origin.py、tests/test_feedback.py、tests/test_interactive.py、tests/test_monitoring.py、tests/test_write_chain.py | T03 | 交互式 Chrome 步骤沿用标准执行和来源核对 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

主入口与独立入口使用当前官方快照选择、同页复核和原动作监测。按本轮计划及每步执行摘要核对采集来源，报告重建复核封存投影。人工与缺口另列。

## Impact Analysis

动态选择未接入原步骤执行。再次整理的观察材料可凭自述获得标准监测标记。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | T03/实现与回归.md，interactive.test.cjs、test_interactive.py、test_delivery_origin.py 和分票验证日志 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T03 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T03 验证记录。

## Risks And Follow-up

本机一致性检查。正式工具联验按所用提交单列。未证明宿主防篡改或安装状态。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T03
