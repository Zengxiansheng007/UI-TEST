# CR-20261214-523 - 真实页面绑定的单动作执行与定位摘要

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / references-and-assets / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T23 |
| Baseline | 70de0e019e47cb1bfe9b50754a0b1f96c9af545a |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-523 |

## Summary

真实页面绑定的单动作执行与定位摘要

## Context And Problem

批次入口无法向主流程返回每次语义操作的 SDK 定位证据或核实最终命中点。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/exploration-delivery.md、scripts/exploration_stage.cjs、scripts/interactive.cjs、tests/interactive.test.cjs | T23 | 真实页面绑定的单动作执行与定位摘要 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

沿用标准计划与阶段入口，提供页面代理构造、语义动作、防重复与只读命中核验。限制日志、上传和报告副本，按本次增量保留动作摘要。

补充基线 89509a9fd5eb6e2761402cd4fbce0016b1e9428b。带定位的回车会再次点击并可能改变插入位置。将聚焦回车限定到同一用例和原步骤紧邻的已核实填写，保存原动作、执行、回执、摘要及定位任务引用。通过焦点和命中核验后按一次 Enter，再用 typeOnly 追加第二行。

## Impact Analysis

批次入口无法向主流程返回每次语义操作的 SDK 定位证据或核实最终命中点。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | node --test skills/explore/tests/interactive.test.cjs 及原有阶段回归。宿主另据本机已装 SDK 验证构造、日志隔离和未授权拦截。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T23 结构验证日志 |

补充验证涵盖动作测试 11 项、SDK 1.17.7 无模型本地多行输入控件对照，实测一次 Enter、无额外点击、保留第一行与最终光标。证据见 T23 补充回归。

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T23 验证记录。

## Risks And Follow-up

本地契约与构造验证。真实模型、业务、报告与独立复核由主流程另行核实。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T23
