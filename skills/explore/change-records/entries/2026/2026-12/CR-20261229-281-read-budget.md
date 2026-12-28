# CR-20261229-281 - Midscene P1 接续按封存原件扣除已派发补读

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.4 L202、249、263 |
| Baseline | f6c7ec30a3b383a74269718355219cd084ccd4c0 |
| Author | Codex |
| Related Records | CR-20261229-282 |

## Summary

逐段复核本轮上限，扣除前段已派发的成功和失败补读，保留其余授权边界及段内序号。

## Context And Problem

逐字比较前段额度会拒绝收窄的本轮快照，原额度也可能在换号后重新可用。落实 #117 v1.4 对 P1 各阶段许可、已用和剩余次数的核对要求。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/attempt_binding.cjs、tests/serial_attempt.test.cjs | P1 接续、离线回归 | Midscene P1 接续按封存原件扣除已派发补读 |

## Decision And Alternatives

沿用现有原件摘要、授权快照与段内计数。由接续入口核算新快照可用上限，避免执行器与投影再次扣减，也避免依赖请求自报的历史消耗。

## Detailed Change

本轮额度必须是正整数，且不超过上一段授权次数减去该段 attempted、restored 的合计次数。denied 不计。阶段、接收方、账号、计划与选择均须相同。接续重试还须满足中间段的剩余额度。

## Impact Analysis

仅影响 P1 已封存接续，不改 P0、写入许可或既有证据。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Midscene P1 接续、消耗、快照与原件回归 | 离线合成原件、原额度与收窄额度对照 | 修复前复现，修复后通过 | checks/Tmidr2/red-mid-js.txt、green-mid-js.txt |
| 兼容回归 | 双路线临场补读及回放 | 通过 | checks/Tmidr2/limited-native.txt、limited-replay.txt |

## Safety And Privacy

仅离线合成输入，无客户数据、外部模型、业务操作、全局更新或发布。原件只读。

## Risks And Follow-up

仅本地候选验证，集成后由主线复核。运行时仍需按当时批准的原件逐项核实。
