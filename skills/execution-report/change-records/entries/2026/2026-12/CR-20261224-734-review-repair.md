# CR-20261224-734 - 首次返回列表和同层写入核实进入终判

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.3 · #170 双轴审查 |
| Baseline | 5cc4f772a8121a4c5827fb27bfa7070a080beffa |
| Author | Codex |
| Related Records | #170 |

## Summary

首次返回列表和同层写入核实进入终判。

## Context And Problem

首次返回的行序与时钟缺口及明确写入反证被后续重算丢弃。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/execution-report/scripts/four_results.py | #170 | 首次返回列表和同层写入核实进入终判 |
| skills/execution-report/scripts/write_effects.py | #170 | 首次返回列表和同层写入核实进入终判 |
| skills/execution-report/tests/test_native_receipts.py | #170 | 首次返回列表和同层写入核实进入终判 |

## Decision And Alternatives

继续从已核实的原件按项判定。任一项缺证时保留缺口，不能用整步状态代替逐项来源。

## Detailed Change

在原投影和可验证标题下，逐项保留列表断言和原值。按对象及预期层级核实受理与拒绝，未知写入别名阻止误通过。

## Impact Analysis

已封存的原始观察和审批范围不变。历史查询及下游判断按各自原始来源复核。

## Validation Evidence

本地受控任务为“核对本次报告结论和可复用的原件”。证据相对 checks/170/review-f052977/repair。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 受控正反检查 | pytest 或 node --test，参数在日志首行 | 通过 | order-green.log、receipt-green.log、terminal.log |
| Skill 包和索引 | validate_create_skill.py 常规及 --require-change-records | 见候选日志 | package-734-base.log、package-734-strict.log |

## Safety And Privacy

仅隔离合成输入。新增内容敏感项检查见 scan.json。不调用真实业务、模型或外部服务。

## Risks And Follow-up

仅验证本地候选行为。对应现场资格、完整套件和正式 PR 另行核对。

Refs: #117、#170
