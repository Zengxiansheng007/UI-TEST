# CR-20261213-510 - 按原始事实引用双路线 P0 并限定 P1 补探

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / downstream-and-handoff / references-and-assets / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T10 |
| Baseline | c7246645e38ad75c8ef6ed31cd74e08a29b7ca15 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-510 |

## Summary

按原始事实引用双路线 P0 并限定 P1 补探

## Context And Problem

原来只重放 Chrome 答复，部分独立读值无法跨路线复用。改名后的写入和评审提议缺少一致的历史核对。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p1-runtime.md、scripts/p1_exploration.cjs、scripts/p1_facts.cjs、tests/p1_anomaly.test.cjs | T10 | 按原始事实引用双路线 P0 并限定 P1 补探 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

两包独立核实原计划、同次读值、原图指针、差异和两种复核历史。新提议和初稿按已批准项、必要抵达与预留记录限制派发。

## Impact Analysis

原来只重放 Chrome 答复，部分独立读值无法跨路线复用。改名后的写入和评审提议缺少一致的历史核对。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | T10/验收.md。四种组合、终态与禁错、改判、只读复入、暂缓、局部批准与跨路线禁重提。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T10 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T10 验证记录。

## Risks And Follow-up

隔离样本，仅验证候选入口。执行者仍需核对真实身份、动作及本轮批准。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T10
