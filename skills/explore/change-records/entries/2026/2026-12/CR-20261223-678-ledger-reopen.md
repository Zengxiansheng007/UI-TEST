# CR-20261223-678 - 按任务复核原许可并沿用首题记录

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, references-and-assets |
| Source | #169 规格复审，联合规格 v1.3 第 125 至 147 行、N24、N27 至 N30 |
| Baseline | c11c6ae0cebfc1742b62e3fbcfa232b6fa6225ee |
| Author | Codex |
| Related Records | CR-20261223-677 |

## Summary

重开时按任务计划与步骤复核已绑定的许可。混合问题在部分答复后仍以首题为准。

## Context And Problem

原先只在发过问题后查回上次决定。零次提问时，原许可撤销后相同组合的新编号会被旧任务沿用。混合题只批改动项后，剩下的首次缺项会触发另一种提问原因，与原记录冲突。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/first_consent.cjs | planDecisions、checkConsent | 独立回查已绑定的编号、暂停前决定和首题元信息 |
| references/first-consent.md | 项目许可 | 说明零提问、暂停和混合题恢复 |
| tests/p1_consistency.test.cjs | N28、N30 | 覆盖首次暂停、审批后暂停、撤销、混合答复和问题冲突 |

## Decision And Alternatives

原日志仅用作核对依据，每次仍查活跃项目许可。暂停不能覆盖已记录的决定。未提问也要核对原编号。复用首题时仍执行事件冲突校验，拒绝未展示过的新字段。

## Detailed Change

对照任务、指令与计划摘要，按步骤取回决定。旧日志没有计划摘要时仅核对有答复或项目依据且步骤、范围和对象均一致的记录。已批准与未决定项分别复核。新授权不回填已撤销的任务。

## Impact Analysis

仅改共享许可复核。主入口和独立入口使用同一份记录。P1 另有封存交接，复核其选中步骤。写入次数、模型用量、Chrome 和正式执行规则未改。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 修复前 | verify-reopen-169.cjs、node --test | 独立 6 组有 3 组失败，首批 9 项中 5 项失败 | checks/169/reopen/red/results.json、red-node.log |
| 初步回归 | node --test | 新增首批 9 项通过 | checks/169/reopen/green-node.log |
| 独立复核 | verify-reopen-169.cjs、verify-decisions-169.cjs | 重开 6 项及限制 7 项全部通过 | checks/169/reopen/final/results.json、final-decisions/results.json |

| 最终回归 | node --test --test-concurrency=1，筛选 N28 reopen、N30、G005、P1 scoped reuses、native | 47 项通过，其中本轮新增 10 项 | checks/169/reopen/suite.log |
| 记录与增量 | validate_create_skill.py --require-change-records、分类行计数、增量敏感模式扫描 | 本地候选通过，新增行无命中 | checks/169/reopen/validated.log、scan.log |

## Safety And Privacy

离线合成数据和本机替身，不涉及真实页面、客户数据和外部模型。

## Risks And Follow-up

本机候选检查不证明真实外部执行或宿主强制能力。旧日志的原始来源仍由调用方核实。

Refs: #117, #169
