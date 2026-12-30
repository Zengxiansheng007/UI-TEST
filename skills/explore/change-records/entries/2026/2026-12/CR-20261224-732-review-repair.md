# CR-20261224-732 - 按原稿核实可见技术项并复查有效反证

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.3 · #170 双轴审查 |
| Baseline | 5cc4f772a8121a4c5827fb27bfa7070a080beffa |
| Author | Codex |
| Related Records | #170 |

## Summary

按原稿核实可见技术项并复查有效反证。

## Context And Problem

明确列出的技术字段被跳过，P1 仍引用已改判项。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/explore/scripts/native_results.cjs | #170 | 按原稿核实可见技术项并复查有效反证 |
| skills/explore/scripts/p1_facts.cjs | #170 | 按原稿核实可见技术项并复查有效反证 |
| skills/explore/scripts/page_actions.cjs | #170 | 按原稿核实可见技术项并复查有效反证 |
| skills/explore/tests/native_results.test.cjs | #170 | 按原稿核实可见技术项并复查有效反证 |
| tests/p1_native_binding.test.cjs | #170 | 按原稿核实可见技术项并复查有效反证 |

## Decision And Alternatives

继续从已核实的原件按项判定。任一项缺证时保留缺口，不能用整步状态代替逐项来源。

## Detailed Change

按原计划和现有许可调用 SDK，业务、技术和按需诊断分列。复用前核当前答复，保留原件与改判，重开后重新判定。

## Impact Analysis

已封存的原始观察和审批范围不变。历史查询及下游判断按各自原始来源复核。

## Validation Evidence

本地受控任务为“核对本次报告结论和可复用的原件”。证据相对 checks/170/review-f052977/repair。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 受控正反检查 | pytest 或 node --test，参数在日志首行 | 通过 | partial-green.log、technical-green.log、p1-green.log |
| Skill 包和索引 | validate_create_skill.py 常规及 --require-change-records | 见候选日志 | package-732-base.log、package-732-strict.log |

## Safety And Privacy

仅隔离合成输入。新增内容敏感项检查见 scan.json。不调用真实业务、模型或外部服务。

## Risks And Follow-up

仅验证本地候选行为。对应现场资格、完整套件和正式 PR 另行核对。

Refs: #117、#170
