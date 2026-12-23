# CR-20261223-679 - 计划修订后复核原任务的撤销和未准步骤

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, references-and-assets |
| Source | #169 规格复审，联合规格 v1.3 第 125 至 147 行、N24、N27 至 N30 |
| Baseline | 6fb5090480de3fe90d59760666d50624c00ac7cf |
| Author | Codex |
| Related Records | CR-20261223-678 |

## Summary

同一任务同一用户指令下，计划修改不能解除原决定的限制。答复仍须对应完整原题。

## Context And Problem

原判定只读取同一计划的决定。修改另一项描述后，已撤销或未获准的动作可能沿用其他任务后来批准的同值组合。复核过程中还发现相同只读范围的分项答复必须分开处理。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/first_consent.cjs | planDecisions、rememberRestriction、checkConsent | 复核原指令下的业务范围、实际对象、编号与停止条件 |
| references/first-consent.md | 项目许可 | 说明计划修订和分项答复的适用边界 |
| tests/p1_consistency.test.cjs | N27 | 改描述、排序、步骤子集、重命名、相同范围、集合对象、新指令等正反例 |

## Decision And Alternatives

保留原题完整计划摘要。跨计划只检查限制，不从旧日志取出新的授权依据。原有效编号和当前许可冲突时停止。已批准与未准步骤即使范围相同也分别判断。

## Detailed Change

同一任务中的原指令和完整作用范围限定复核。有限集合同时核具体对象。暂停首轮已绑定的编号仍要复核。改计划后沿用停止条件，记录原计划引用，不重复提问。原题收到有效答复后重新读取现行许可，不沿用中途的停点副本。

## Impact Analysis

主流程、独立阶段与 P1 选中步骤共享复核。新任务、新指令、不同对象和仍有效的原许可分别验证。未改变业务写入计次、模型通道、Chrome 和正式执行规则。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 修复前 | verify-task-reentry-169.cjs、node --test | 独立 7 组中 5 组误放行，首轮 9 项测试失败 8 项 | checks/round-6fb5090/task-reentry/results.json、checks/169/scope-resume/red-node.log |
| 同范围对照 | node --test | 初次修复后一项同范围选择失败，修订后本轮新增 13 项通过 | checks/169/scope-resume/red-choices.log、choices.log |

| 最终回归 | node --test --test-concurrency=1，筛选 N27 revised、N28 reopen、N30、G005、P1 scoped reuses、P1 delta、P1 added field、native | 78 项通过 | checks/169/scope-resume/suite.log |
| 三组独立复核 | verify-task-reentry-169.cjs、verify-reopen-169.cjs、verify-decisions-169.cjs | 跨计划 7 项、原题重开 6 项、限制 7 项均通过 | checks/169/scope-resume 下 final/results.json、reopen/results.json、decisions/results.json |
| 记录与增量 | validate_create_skill.py --require-change-records、分类行计数、增量敏感模式扫描 | 本地候选通过，新增行无命中 | checks/169/scope-resume/validated.log、scan.log |

## Safety And Privacy

本机离线合成数据与本地回环测试，不操作真实页面或调用外部模型。

## Risks And Follow-up

步骤失去原标识且无法区分同范围未准项时保留停点。回原题核对或按新指令重新评估。候选检查未核实真实模型与宿主独立强制。

Refs: #117, #169
