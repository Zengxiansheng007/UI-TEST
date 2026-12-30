# CR-20261223-163 - 核实删除重查时点与自动保存对象

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff / safety-and-governance / references-and-assets |
| Source | #162 受控回归失败 |
| Baseline | fc43456787362ea51554e1c80949b7ad156a7a75 |
| Author | Codex |
| Related Records | #117 v1.3 |

## Summary

核实删除重查时点与自动保存对象。

## Context And Problem

早于删除的查询可能被采信。显式串行编辑计划无法声明输入或失焦触发的自动保存。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/durable_readback.cjs | 核实删除重查时点与自动保存对象 | 变更对应判据及回归 |
| scripts/ui_test_core/interactive_projection.py | 核实删除重查时点与自动保存对象 | 变更对应判据及回归 |
| scripts/ui_test_core/interactive_flow.py | 核实删除重查时点与自动保存对象 | 变更对应判据及回归 |
| scripts/effect_guard.cjs | 核实删除重查时点与自动保存对象 | 变更对应判据及回归 |
| references/interactive-exploration.md | 核实删除重查时点与自动保存对象 | 变更对应判据及回归 |
| tests/test_interactive.py | 核实删除重查时点与自动保存对象 | 变更对应判据及回归 |
| tests/interactive.test.cjs | 核实删除重查时点与自动保存对象 | 变更对应判据及回归 |
| tests/test_readback_replay.py | 核实删除重查时点与自动保存对象 | 变更对应判据及回归 |
| tests/readback_guard.test.cjs | 核实删除重查时点与自动保存对象 | 变更对应判据及回归 |

## Decision And Alternatives

复用已有对象与观察时点，保持原始证据和已用次数。

## Detailed Change

重查从删除观察窗结束后开始。对显式批准的串行编辑，校验唯一触发动作、账号、对象编号、状态和一次额度。其他自动保存路径沿用原有边界。

## Impact Analysis

影响两路探索的判定与交付，旧报告保持原样。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 离线回归 | pytest 与受控样本 | 两路线过早查询均复现，重查 Node 和 Python 回归通过。串行自动保存计划、身份和余量回归见 green-auto、short-path 与 green-auto-identity。 | checks/162/continue |

## Safety And Privacy

增量仅使用合成数据，敏感内容检查见同目录。未访问真实环境，未申请安装或晋级。

## Risks And Follow-up

现场验证另计，保留重查、重开和自动保存时点的原始证据。

Refs: #162 T44
