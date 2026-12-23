# CR-20261223-864 - 单项重开、反证与跨批沿用

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | review |
| Change Type | fixed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 #164 |
| Baseline | 715ab329 |
| Author | Codex |
| Related Records | CR-20261223-865, CR-20261223-866, CR-20261223-867 |

## Summary

单项重开、反证与跨批沿用。

## Context And Problem

旧答复只能改变异常分类，不能标识可靠反证或明确的跨批范围。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | 探索批末 | 单项重开、反证与跨批沿用 |
| scripts/decisions.py | 探索批末 | 单项重开、反证与跨批沿用 |
| tests/test_decisions.py | 探索批末 | 单项重开、反证与跨批沿用 |

## Decision And Alternatives

以已核实的原稿和当次观察为依据，沿用批次答复和登记入口。原始待审、早先版本和尝试回执均保留。

## Detailed Change

重放每次答复，保留选中项和依据。仅同批同一步的可核读值可纠正初判。沿用旧答复时核对明确要求、原始范围与当前有效版本。

## Impact Analysis

v1.3 同一批次按用例和分支去重。旧版统计沿用原口径。审批、P1、正式 V5 和业务写入额度独立。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 工作流入口 | pytest 批次、原稿、原生断言 | 30 通过 | checks/164/implementation/entry.log |
| 四项判定 | pytest 原稿、监测、原生回执 | 78 通过 | checks/164/implementation/four.log |
| 受控两路四例 | pytest test_decisions.py | 见各轮实测日志 | checks/164/implementation/green1.log、green-proof.log、green-reuse.log、final-v13.log |
| 包与记录 | validate_create_skill.py --require-change-records | 候选检查见日志 | checks/164/implementation/strict-review.log |

## Safety And Privacy

测试仅用本地合成事实。敏感字段由包校验和变更行扫描核对，详见 checks/164/implementation/scan.log。未发送原件或执行客户业务。

## Risks And Follow-up

本地受控验证不覆盖真实浏览器、模型调用、全局安装和发布。实跑依据由独立验收记录提供。

Refs: #117, #164
