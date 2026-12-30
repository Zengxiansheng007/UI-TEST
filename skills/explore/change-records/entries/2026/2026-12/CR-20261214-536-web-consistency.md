# CR-20261214-536 - 核对本次获准的模型视口和唯一操作对象

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T36 |
| Baseline | 2498af841c114a41f8864900f6d092fde66330f6 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-536 |

## Summary

核对本次获准的模型视口和唯一操作对象

## Context And Problem

此前 SDK 发往模型的实际图文未经逐项核对，标准动作可能在回读前误点邻行。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/first-consent.md、scripts/interactive.cjs、scripts/model_destination.cjs、scripts/model_viewport.cjs、scripts/page_actions.cjs、tests/model_viewport.test.cjs | T36 | 核对本次获准的模型视口和唯一操作对象 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

沿用许可、现场核对和 SDK。逐次检查当前页、原始定位视口、定位指令和静态消息，保留受控原件引用。执行前核对唯一命中，失效时停止操作。

## Impact Analysis

此前 SDK 发往模型的实际图文未经逐项核对，标准动作可能在回读前误点邻行。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | model_viewport.test.cjs、入口及模型去向回归，T36 本机 Chrome、SDK、备用服务和代理接收对照。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T36 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T36 验证记录。

## Risks And Follow-up

只验证合成项目、实际 SDK 及本地接收端。真实模型、独立宿主强制边界和安装未验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T36
