# CR-20261215-714 - 核实导航落点、当例前提和标准恢复证据

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审 |
| Baseline | 0d2f532d45565b71dda1177c49f5e4958ba1325f |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-714 |

## Summary

核实导航落点、当例前提和标准恢复证据

## Context And Problem

导航超时或撤销后可能采集未获准页面，必要状态失效会误停独立例。标准对账遗漏停点冲突，并可能误拒真实控件回读。授权差异样本重用了已发对象。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/attempt_binding.cjs、scripts/exploration_stage.cjs、scripts/page_actions.cjs、scripts/stage_capture.cjs、scripts/stage_monitor.cjs、scripts/step_observation.cjs、tests/linked_stage.test.cjs | #117 集成复审 | 核实导航落点、当例前提和标准恢复证据 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

保护普通与独立新窗的落地核验和失败路径。按原计划核对当例停点，区分控件与断言实际回读、缺读值及准备状态。前提不符隔离依赖，宿主中断保留整批停止。差异样本按有限许可集合分配不同对象，重入同一对象必须被拒绝。

## Impact Analysis

导航超时或撤销后可能采集未获准页面，必要状态失效会误停独立例。标准对账遗漏停点冲突，并可能误拒真实控件回读。授权差异样本重用了已发对象。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | CR-20261215-714。linked_stage.test.cjs 检查撤销、来源与前置状态，test_first_consent.py 检查新窗口和 G011，test_attempt_binding.py 检查标准终态与回读。参见 0d2f532d 复审的实施与回归记录。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | #117 集成复审 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 #117 集成复审 验证记录。

## Risks And Follow-up

合成页面和替身，未验真实浏览器、外部模型、项目或独立宿主。保留旧证据，不新增产品授权。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审
