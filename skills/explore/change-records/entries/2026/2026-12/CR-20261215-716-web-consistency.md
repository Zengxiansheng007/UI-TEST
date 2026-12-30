# CR-20261215-716 - 撤销后停止页面提示与回读请求

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审 |
| Baseline | aff32c693e8ae462d1e2fa45e2d10b9296da24be |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-716 |

## Summary

撤销后停止页面提示与回读请求

## Context And Problem

回读结束时撤销许可，原观察器仍能读到变化后的提示。宿主也会发出下一次队列读取、身份查询或回读重试，普通截图包装可能漏传停点。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/page_actions.cjs、scripts/stage_capture.cjs、scripts/stage_monitor.cjs、scripts/step_observation.cjs、tests/linked_stage.test.cjs | #117 集成复审 | 撤销后停止页面提示与回读请求 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

有许可约束的标准步骤在页面变化时只通知宿主。每次收取、复扫或回读前核实许可，未确认的异步结果不交付。收尾释放句柄，保留原派发与在途写入未知。普通和关联阶段使用同一停点信息跳过失效截图。未接入该许可的 Chrome 入口保留原行为。

## Impact Analysis

回读结束时撤销许可，原观察器仍能读到变化后的提示。宿主也会发出下一次队列读取、身份查询或回读重试，普通截图包装可能漏传停点。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | CR-20261215-716。linked_stage.test.cjs 覆盖异步变化、重试、派发前撤销和截图包装。aff32c69 复审的 capture-browser.log、capture-dialog.log、capture-poc.log 与 capture-withdraw.log 核对真实同文档回调、弹窗和跨入口撤销。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | #117 集成复审 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 #117 集成复审 验证记录。

## Risks And Follow-up

本机离线浏览器和合成许可，短于主机复核往返的瞬时提示可能不可见。不验证客户场景、外部模型、独立宿主或 PR。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审
