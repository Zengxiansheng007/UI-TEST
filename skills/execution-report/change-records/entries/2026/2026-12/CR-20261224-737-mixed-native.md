# CR-20261224-737 - 按计划中的唯一业务标题核实列表

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.3 · #170 双轴复审 |
| Baseline | 243226f1993a7f02b5f774dc1058216995399187 |
| Author | Codex |
| Related Records | CR-20261224-734 |

## Summary

按计划中的唯一业务标题核实列表。

## Context And Problem

原稿多列指定技术、诊断或漏排业务项时，列表比较结果被错误忽略。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/execution-report/scripts/four_results.py | _order_anchor | 按标题证据核实列表结论 |
| skills/execution-report/tests/test_native_receipts.py | 两路回归 | 覆盖附加原稿断言、错绑与未执行项 |

## Decision And Alternatives

逐项比对原稿、计划和原生证据。计划的技术项不能替代业务义务，选填诊断不增加执行动作。

## Detailed Change

按当前步的唯一计划业务 ID 匹配原生结果和列表标题。错绑或缺证时保留缺口，已证不符时保留失败以及其他漏项。

## Impact Analysis

仅影响 v1.3 原生结果的绑定与列表判定。旧包范围、操作及模型可见权限不变。

## Validation Evidence

本轮本地任务为“核对唯一列表标题以及同版原稿中业务和指定技术读值”。证据相对 checks/170/review-243226f/repair。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 受控正反检查 | pytest 或 node --test，参数在日志首行 | 通过 | order-red.log、native-green.log |
| Skill 包和索引 | validate_create_skill.py 常规及 --require-change-records | 见候选日志 | package-737-base.log、package-737-strict.log |

## Safety And Privacy

仅隔离合成输入。新增内容敏感项检查见 scan.json。无真实业务、模型或外部服务。

## Risks And Follow-up

受控 SDK 形状只能验本地入口、证据和判定。真实运行、完整套件和 PR 检查分开登记。

Refs: #117、#170
