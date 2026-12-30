# CR-20261223-867 - 探索交付按实际判定衔接

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 #164 |
| Baseline | 715ab329 |
| Author | Codex |
| Related Records | CR-20261223-864, CR-20261223-865, CR-20261223-866 |

## Summary

探索交付按实际判定衔接。

## Context And Problem

计划和交互入口沿用执行阶段旧状态，仅额外待审也会拦截业务已通过的交付。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | 探索批末 | 探索交付按实际判定衔接 |
| scripts/ui_test_core/interactive_flow.py | 探索批末 | 探索交付按实际判定衔接 |
| scripts/ui_test_core/workflow.py | 探索批末 | 探索交付按实际判定衔接 |
| tests/test_chrome_batch.py | 探索批末 | 探索交付按实际判定衔接 |

## Decision And Alternatives

以已核实的原稿和当次观察为依据，沿用批次答复和登记入口。原始待审、早先版本和尝试回执均保留。

## Detailed Change

两入口共用本批有效判定，保留原登记状态。额外待审单独交接。写入未知保持停止，不以答复替代授权。

## Impact Analysis

v1.3 同一批次按用例和分支去重。旧版统计沿用原口径。审批、P1、正式 V5 和业务写入额度独立。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 工作流入口 | pytest 批次、原稿、原生断言 | 30 通过 | checks/164/implementation/entry.log |
| 四项判定 | pytest 原稿、监测、原生回执 | 78 通过 | checks/164/implementation/four.log |
| 受控两路四例 | pytest test_decisions.py | 见各轮实测日志 | checks/164/implementation/green1.log、green-proof.log、green-reuse.log、final-v13.log |
| 包与记录 | validate_create_skill.py --require-change-records | 候选检查见日志 | checks/164/implementation/strict-ui-test.log |

## Safety And Privacy

测试仅用本地合成事实。敏感字段由包校验和变更行扫描核对，详见 checks/164/implementation/scan.log。未发送原件或执行客户业务。

## Risks And Follow-up

本地受控验证不覆盖真实浏览器、模型调用、全局安装和发布。实跑依据由独立验收记录提供。

Refs: #117, #164
