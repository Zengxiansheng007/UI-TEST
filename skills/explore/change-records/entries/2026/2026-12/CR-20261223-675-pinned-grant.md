# CR-20261223-675 - 沿用提问时的许可并复核最新请求上限

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, references-and-assets, downstream-and-handoff |
| Source | #169 双轴复核，联合规格 v1.3 第 128–146 行、N24、N29、N30 |
| Baseline | 10c9eceb6f11d074bd8bd7b02b4acc1f51663527 |
| Author | Codex |
| Related Records | CR-20261223-674 |

## Summary

增量决定及写入使用提问时选定的那一条许可。保留更新后的请求上限，临时提额不随新动作转移。

## Context And Problem

原先在答复、登记和写入时重复选择最相近的组合。限额变更改变排列顺序，同批早先写入的许可也会参与后续匹配。任务许可还把当前临时提额当成了原始上限。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/first_consent.cjs | checkConsent | 逐步回读原对照，完成登记的组合重开时核对自身许可 |
| scripts/project_consent.cjs | baseline、record、grant、permanent | 复用同一对照，区分原上限和临时调整 |
| scripts/p1_selection.cjs | planSelection、grantFor、applyReply | 按完整请求查回各步原许可引用并随所选步骤交给阶段复核 |
| references/first-consent.md | 项目许可的差异与撤销 | 明确答复时无对照、失效和重开的处理 |
| tests/p1_consistency.test.cjs | G005 与 P1 delta | 复用单步、多步和 P1 夹具核对字段来源、额度、重开和期限 |

## Decision And Alternatives

只调整排序无法避免新增的相近许可替换原对照。保存对照编号，答复时查其有效状态和当前上限，避免冻结已经过时的额度。

## Detailed Change

无对照的原问题继续要求补齐所有缺项。撤销后不能改借其他组合。P1 从任务日志查回完整请求对应的对照，在独立阶段复查。任务许可派生其他动作时回查其原始或最新非临时额度，取更严的任务限制。原动作仍按当前许可执行。

## Impact Analysis

影响 Midscene 主入口和独立入口共用的许可核对。沿用原任务账本和历史提问格式，已有已封存的 P1 结果继续只读重开。未更改模型传输、正式执行、Chrome 和已耗次数。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 反例 | 离线验算脚本，调用 checkConsent 与 assertCurrent | 三项从失败变为通过，执行前返回 0、两项均为 0、仅本次 1 | checks/169/binding/{red-limits,final-limits}/results.json |
| 定向回归 | node --test --test-concurrency=1，按 G005、P1 delta、P1 scoped、新增字段、N30 筛选 | 44 项通过 | checks/169/binding/green3.log |
| 主入口 | pytest 筛选项目增量、隔离、非法上限 | 3 项通过 | checks/169/binding/main.log |
| 包与扫描 | validate_create_skill.py --require-change-records、增量敏感模式检查 | 候选无发现，新增行无敏感模式命中 | checks/169/binding/validated.log、scan.log |

## Safety And Privacy

只用合成对话、隔离项目和离线测试替身。没有真实业务、外部模型或远端操作。

## Risks And Follow-up

本地结果只覆盖许可逻辑。未经独立宿主验收，实际业务授权、真实对话次数及模型出口仍需另验。

Refs: #117, #169
