# CR-20261215-715 - 导航落地核验期间暂停网页提示取值

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审 |
| Baseline | 8a29dbb07ebd547cd676b9bda9187e9428e2538b |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-715 |

## Summary

导航落地核验期间暂停网页提示取值

## Context And Problem

同文档导航可能沿用原监听器，变更通知和收尾扫描会读取未核准的提示。延迟关闭弹窗还会改写中断回执。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/page_actions.cjs、scripts/stage_monitor.cjs、tests/linked_stage.test.cjs | #117 集成复审 | 导航落地核验期间暂停网页提示取值 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

原页基线后暂停网页提示，许可、入口与业务面核实后恢复。收尾复查许可和入口，未通过时断开监听并回收句柄，保留缺口和原有 POC 裁剪。弹窗中断后不补读或改写派发结果。普通监听与 Chrome 路线保持原行为。

## Impact Analysis

同文档导航可能沿用原监听器，变更通知和收尾扫描会读取未核准的提示。延迟关闭弹窗还会改写中断回执。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | CR-20261215-715。linked_stage.test.cjs 覆盖撤销、超时、正常恢复与回读后撤销。8a29dbb0 复审的 browser-verified.log 与 poc-verified.log 记录离线 Chromium 同文档跳转及弹窗。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | #117 集成复审 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 #117 集成复审 验证记录。

## Risks And Follow-up

仅本机合成页及受控授权样本。未验真实项目、外部模型、独立宿主或实际 PR。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审
