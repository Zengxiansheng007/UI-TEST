# CR-20261221-735 - 独立判定业务删除与接口受理

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117 公告删除验收补充 |
| Baseline | 2a53cc74d77a26d3b7ed9f1f161c371e5c1ea72b |
| Author | Codex |
| Related Records | CR-20261220-728 / CR-20261221-730 |

## Summary

以唯一对象、一次确认、当次成功提示与完整独立查无核实业务结果，接口未知仍按未知保留。

## Context And Problem

原回归将未归属的自然回执与业务结果混在一起，阻止了已批准的只读核验。仅有查无也无法排除错误筛选或旧提示。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/durable_readback.cjs | begin、anchor、observe | 核对单次派发、原始提示、反证和同名对照 |
| scripts/interactive.cjs | 观察收尾 | 核对实际调用时点，保留未归属信号 |
| scripts/ui_test_core/interactive_projection.py | 发布重算 | 重放原证据，分列业务结果和受理状态 |
| references/interactive-exploration.md | 同页查回 | 说明四项证据与禁止重提规则 |
| tests/readback_guard.test.cjs、tests/test_readback_replay.py | 回归 | 无回执、同名、反证、篡改、复核 |

## Decision And Alternatives

沿用串行计划及同一对象的连续查回，不放宽匹配器，不用普通 HTTP 成功状态推断受理。

## Detailed Change

原写入保持未知。发布时独立重算原题与现题下的完整结果，核对同名对照及确认时点。同次拒绝、失败、撤销或回滚提示否决成功，提示时刻须落在实际派发后且不晚于监测关窗。复核仅消费绑定到原操作和证据引用的业务结论。

## Impact Analysis

创建、编辑、其他未知写入与未解除的异常沿用原处理。缺少必要原件的历史执行不追认。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 初始对照 | 未归属、缺提示与回滚 | 已复现 | 执行与发布的失败样本 |
| 执行 | node --test tests/readback_guard.test.cjs | 34 项通过 | ui-test 执行器合成样本 |
| 发布与复核 | python -B -m pytest -o pythonpath=scripts tests/test_readback_replay.py | 38 项通过 | ui-test 同页查回与复核对照 |
| 既有复核 | python -B -m pytest tests/test_decisions.py | 12 项通过 | review 独立回归 |

## Safety And Privacy

回归使用合成记录。没有新增业务许可、主动接口操作、重复删除或凭据采集。

## Risks And Follow-up

同名对照不完整、身份不明或证据冲突时不能判成功。真实业务与远端检查另核。

Refs: #117
