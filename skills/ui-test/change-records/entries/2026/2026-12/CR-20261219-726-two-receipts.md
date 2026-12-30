# CR-20261219-726 - 两份受理回执接续原任务

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.1 局部异常与重复写入限制 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a 及原候选副本 |
| Author | Codex |
| Related Records | CR-20261219-724, CR-20261219-725 |

## Summary

串行任务中已有两份受理回执时，沿用原始业务对象，只签发余下步骤。

## Context And Problem

第二个对象已受理后，如果下一只读步骤被拦截，原有机制只认识首个已受理对象，不能接续到已受理的第二个对象的清理。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_flow.py、scripts/ui_test_core/workflow.py | 范围 | 两对象引用互斥条件和顺序 |
| scripts/interactive.cjs、scripts/effect_guard.cjs | 写前核验 | 按对象分别绑定原始回执、身份和本次许可 |
| scripts/ui_test_core/interactive_publish.py | 封存 | 保留两个原始主体 |
| references/interactive-exploration.md | 串行接续 | 已受理对象接续规则 |
| tests/test_interactive.py、tests/interactive_resume.test.cjs | 回归 | 核验重复创建、引用来源及对象错配 |

## Decision And Alternatives

沿用同一任务的实际受理记录。重新创建会改变待验数据和手机端已有读态。

## Detailed Change

同一 Midscene 显式串行任务完成第二次创建后，如需从只读步骤接续，保留 scope.resume_create，改用与其字段相同的 scope.resume_second 引用同一任务中第二个已受理对象。两个引用分别锁定原始批次、步骤、许可、对象、主体、账号及首次可见标识。仅允许经过原始历史校验的后缀计划。两项创建均从当前计划和许可中移除，不接受额外对象或同批的 resume_cancelled。每次写入前校验原件、当前账号和目标，删除前核对相应对象的原始标识。封存时保留两份来源。

## Impact Analysis

此接续仅适用上述已有两条受理记录的 Midscene 批次。Chrome 及未接续计划授权不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 计划 | pytest test_interactive.py -k resume | 34 项通过 | 合法接续与重复创建先复现再修正 |
| 受理对象 | node --test tests/interactive_resume.test.cjs | 4 项通过 | 错用首条身份被拒，正确第二条允许清理 |
| 封存 | CR-20261219-725 | 44 项通过 | 分别验证两个对象的原始标识 |

## Safety And Privacy

不发放额外创建权限。合成测试中不使用实际账号或凭据。

## Risks And Follow-up

需要配套支持原始任务链校验的 explore 版本。未知结果不可转为已受理。

Refs: #117，CR-20261219-725
