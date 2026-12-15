# CR-20261213-507 - 两条探索路线共用反馈与技术异常判定

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T07 |
| Baseline | f9ace996322c73bc921ca483aca5574039682f43 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-507 |

## Summary

两条探索路线共用反馈与技术异常判定

## Context And Problem

Midscene 普通动作只在声明观察时回读，交互选择未传到执行器，注入构造器一律显示为模型动作。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/exploration-delivery.md、scripts/exploration_stage.cjs、scripts/p1_exploration.cjs、scripts/page_actions.cjs、scripts/publish_observations.py、scripts/stage_monitor.cjs、scripts/stage_monitor.py、tests/page_actions.test.cjs、tests/stage_monitor.test.cjs、tests/takeover.test.cjs | T07 | 两条探索路线共用反馈与技术异常判定 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

在单独和主入口共用的阶段内核对原预期，绑定页面与子文档，按唯一交互候选执行，记录实际执行方、独立回读、两个观察区间、正负向结果与迟到归属。外部回调不能提供标准覆盖。保留旧报告和正式执行来源。

## Impact Analysis

Midscene 普通动作只在声明观察时回读，交互选择未传到执行器，注入构造器一律显示为模型动作。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | stage_monitor.test.cjs 六项受控样本、Chrome 关联回归和阶段报告验证。来源、工作树增量扫描与各包结构检查见 T07 本地验证记录。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T07 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T07 验证记录。

## Risks And Follow-up

本机构造器匹配只证明加载的 SDK 导出身份，替身不证明模型运行。真实路线、模型授权和安装另验。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T07
