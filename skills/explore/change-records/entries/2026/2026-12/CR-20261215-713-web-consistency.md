# CR-20261215-713 - 区分独立例停点、实际派发和对账缺证

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审 |
| Baseline | 43c102ae1f693d6288cb0292dc102cdcaeb293cd |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-713 |

## Summary

区分独立例停点、实际派发和对账缺证

## Context And Problem

同名目标会误停整批，新开窗口的显式首步可能误用空白页核验。导航失联和回执缺失时，恢复可能把已派发步骤列为未执行。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/attempt_binding.cjs、scripts/exploration_stage.cjs、scripts/page_actions.cjs、scripts/reconcile.cjs、scripts/stage_monitor.cjs、tests/linked_stage.test.cjs、tests/stage_monitor.test.cjs | #117 集成复审 | 区分独立例停点、实际派发和对账缺证 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

按已声明依赖继续，核对新窗口来源、落地及许可。按工具调用和原始回执区分返回、效果未知和未执行。标准及交互终态和逐步原件冲突时，暂停只读对账。

## Impact Analysis

同名目标会误停整批，新开窗口的显式首步可能误用空白页核验。导航失联和回执缺失时，恢复可能把已派发步骤列为未执行。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | CR-20261215-713。test_first_consent.py 核对歧义与新窗，test_attempt_binding.py 核对断线、重定向和终态冲突，linked_stage.test.cjs 与 stage_monitor.test.cjs 核对相邻停点。详见本轮本地检查日志。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | #117 集成复审 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 #117 集成复审 验证记录。

## Risks And Follow-up

合成项目和受控执行器，未运行真实浏览器、模型、客户业务或宿主安装。旧证据按原字段核对，不补写。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审
