# CR-20261213-514 - 保留采集故障并在离开唯一现场前复查整页

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T14 |
| Baseline | f9bf6a844c0f367e191e7ee1922889c59e84d161 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-514 |

## Summary

保留采集故障并在离开唯一现场前复查整页

## Context And Problem

提交前无效原图不会阻止操作，独立回读与补拍记录缺少现场处置依据。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/exploration-delivery.md、scripts/exploration_stage.cjs、scripts/p1_exploration.cjs、scripts/page_actions.cjs、scripts/stage_capture.cjs、tests/onsite_mid.test.cjs、tests/page_actions.test.cjs、tests/stage_monitor.test.cjs | T14 | 保留采集故障并在离开唯一现场前复查整页 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

本机核对原图、对象和时点，故障及独立读值分开保存。只允许同页补拍，原许可下核实稳定详情后允许带缺口继续。报告呈现首次故障、修复与补拍，留存原结论。

接入关联用例的 runPair。保持原先授权重绑定检查，B02 在首次打开对话框后、确认动作前执行整页核查。若图中对象不符，记录原步骤与已消耗的首次动作，不再点击确认或继续 A10。linked_stage.test.cjs 包含该停点及原恢复回归。

## Impact Analysis

提交前无效原图不会阻止操作，独立回读与补拍记录缺少现场处置依据。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | onsite.test.cjs、onsite_mid.test.cjs、test_page_evidence.py、恢复回归和隔离现场见 T14 验收。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T14 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T14 验证记录。

## Risks And Follow-up

本机候选。执行方负责现场看图。原始证据不发布，实际模型与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T14
