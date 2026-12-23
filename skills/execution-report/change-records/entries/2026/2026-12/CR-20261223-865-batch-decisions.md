# CR-20261223-865 - 按实际影响汇总四项判定

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 #164 |
| Baseline | 715ab329 |
| Author | Codex |
| Related Records | CR-20261223-864, CR-20261223-866, CR-20261223-867 |

## Summary

按实际影响汇总四项判定。

## Context And Problem

辅助图缺失只统计到步骤，历史通过用语与业务判定混用。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | 探索批末 | 按实际影响汇总四项判定 |
| scripts/__init__.py | 探索批末 | 按实际影响汇总四项判定 |
| scripts/acceptance.py | 探索批末 | 按实际影响汇总四项判定 |
| scripts/four_results.py | 探索批末 | 按实际影响汇总四项判定 |
| scripts/review_report.py | 探索批末 | 按实际影响汇总四项判定 |
| scripts/stage_report.py | 探索批末 | 按实际影响汇总四项判定 |

## Decision And Alternatives

以已核实的原稿和当次观察为依据，沿用批次答复和登记入口。原始待审、早先版本和尝试回执均保留。

## Detailed Change

按原例和分支统计完成及业务结果，另列待审组、发生次数、额外缺陷、辅助图和写入风险。保留初判并为每次裁决链接原步骤。

## Impact Analysis

v1.3 同一批次按用例和分支去重。旧版统计沿用原口径。审批、P1、正式 V5 和业务写入额度独立。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 工作流入口 | pytest 批次、原稿、原生断言 | 30 通过 | checks/164/implementation/entry.log |
| 四项判定 | pytest 原稿、监测、原生回执 | 78 通过 | checks/164/implementation/four.log |
| 受控两路四例 | pytest test_decisions.py | 见各轮实测日志 | checks/164/implementation/green1.log、green-proof.log、green-reuse.log、final-v13.log |
| 包与记录 | validate_create_skill.py --require-change-records | 候选检查见日志 | checks/164/implementation/strict-execution-report.log |

## Safety And Privacy

测试仅用本地合成事实。敏感字段由包校验和变更行扫描核对，详见 checks/164/implementation/scan.log。未发送原件或执行客户业务。

## Risks And Follow-up

本地受控验证不覆盖真实浏览器、模型调用、全局安装和发布。实跑依据由独立验收记录提供。

Refs: #117, #164
