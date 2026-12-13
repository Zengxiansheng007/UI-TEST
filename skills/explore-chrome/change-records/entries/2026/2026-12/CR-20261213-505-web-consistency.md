# CR-20261213-505 - 在原批次调用审核并接续同一对象

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T05 |
| Baseline | 033c5b0c7b2f77ddd4d8519289e98f8f241d6a54 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-505 |

## Summary

在原批次调用审核并接续同一对象

## Context And Problem

原批次按整例串行，未核实关联计划，跨例的连续状态无法验证。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/p0-runtime.md、scripts/batch_transfer.py、scripts/linked_case.cjs、scripts/linked_case.py、scripts/publish.py、scripts/step_actions.cjs、scripts/write_chain.py、tests/chain_sample.cjs、tests/linked.test.cjs、tests/test_linked.py | T05 | 在原批次调用审核并接续同一对象 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

主入口核对双方批准的关联声明。原调用者、审核方共用已验证对象、会话与前序写入记录，交接和返回均独立回读。原始顺序与两例索引指向同一尝试。

## Impact Analysis

原批次按整例串行，未核实关联计划，跨例的连续状态无法验证。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_linked_batch.py、test_linked.py 和 linked.test.cjs 核实原计划、同一对象、撤权和真实顺序。定向回归及现场证据见 T05 验收。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T05 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T05 验证记录。

## Risks And Follow-up

覆盖相邻且同页的关联计划。中断恢复、报告筛选与真实项目分别验收。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T05
