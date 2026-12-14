# CR-20261215-712 - 独立窗口按有效许可导航，按逐步原件只读对账

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审 |
| Baseline | 682e00ef410764aab9d2af332185140ca7edb77a |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-712 |

## Summary

独立窗口按有效许可导航，按逐步原件只读对账

## Context And Problem

普通批次受阻后可能沿用旧页，开窗时撤销仍可能发起导航。交互或标准交付中断后，已回读的步骤可能被列为未执行。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/attempt_binding.cjs、scripts/continuation_window.cjs、scripts/exploration_stage.cjs、scripts/page_actions.cjs、tests/linked_stage.test.cjs | #117 集成复审 | 独立窗口按有效许可导航，按逐步原件只读对账 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

按首步许可核对独立窗口和目标，创建窗口和导航分别复查。标准步骤与交互原件均在交付前登记当次摘要，对账区分真实派发、回读、预留和未执行。

## Impact Analysis

普通批次受阻后可能沿用旧页，开窗时撤销仍可能发起导航。交互或标准交付中断后，已回读的步骤可能被列为未执行。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | CR-20261215-712。linked_stage.test.cjs 验证开窗撤销及后续用例，test_first_consent.py 验证主入口及独立入口，test_attempt_binding.py 验证两类断线与错件拒绝。另见本轮结构、记录和运行日志。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | #117 集成复审 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 #117 集成复审 验证记录。

## Risks And Follow-up

本机合成页面与执行器替身，未执行真实业务、模型、全局安装或独立宿主认证。先前缺少逐步摘要的历史尝试不补写。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审
