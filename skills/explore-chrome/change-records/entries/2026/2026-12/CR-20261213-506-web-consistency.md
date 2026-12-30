# CR-20261213-506 - 原批次关联中断只读对账并共享写入次数

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T06 |
| Baseline | 96921659a3ae6117854efd89e2045b128bf92254 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-506 |

## Summary

原批次关联中断只读对账并共享写入次数

## Context And Problem

按按钮名预留可能在另一入口重复办理。关联中断后无法核对原进度。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md、scripts/linked_case.cjs、scripts/linked_recovery.cjs、scripts/step_actions.cjs、tests/chain_sample.cjs、tests/recovery.test.cjs | T06 | 原批次关联中断只读对账并共享写入次数 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

按批准对象和状态迁移共享独占预留。保留原批和原步骤，恢复先在原窗口独立核对最新状态与已用次数。未知停止依赖操作，独立例另开顶层窗口。

追加复查覆盖已中断的信号、原按钮记录与阶段预留不一致，以及前序自然响应未决。丢失或冲突的记录不能支持后续写入。已中断的入口不再派发。保留原先展示差异与未知效果。

## Impact Analysis

按按钮名预留可能在另一入口重复办理。关联中断后无法核对原进度。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | recovery.test.cjs、linked.test.cjs、write_chain.test.cjs 与 chrome_batch.test.cjs 通过定向回归。实测及变更记录检查见工单验收。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T06 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T06 验证记录。

## Risks And Follow-up

只在原项目和同一文档恢复。封存批次仅供只读查询。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T06
