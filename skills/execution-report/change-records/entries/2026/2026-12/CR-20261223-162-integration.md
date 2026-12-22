# CR-20261223-162 - 按同一对象分列写入结果

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff |
| Source | #162 受控回归失败 |
| Baseline | fc43456787362ea51554e1c80949b7ad156a7a75 |
| Author | Codex |
| Related Records | #117 v1.3 |

## Summary

按同一对象分列写入结果。

## Context And Problem

其他对象的回执会污染发送及送达层。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/write_effects.py | 按同一对象分列写入结果 | 变更对应判据及回归 |
| tests/test_native_receipts.py | 按同一对象分列写入结果 | 变更对应判据及回归 |

## Decision And Alternatives

复用已有对象与观察时点，保持原始证据和已用次数。

## Detailed Change

过滤不相符的整个回执，保留原件和独立核实的业务断言。

## Impact Analysis

影响两路探索的判定与交付，旧报告保持原样。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 离线回归 | pytest 与受控样本 | 两路线错误对象各复现一次，pytest test_native_receipts.py 50 项通过。日志 red-other 和 green-other。 | checks/162/continue |

## Safety And Privacy

增量仅使用合成数据，敏感内容检查见同目录。未访问真实环境，未申请安装或晋级。

## Risks And Follow-up

现场验证另计，保留重查、重开和自动保存时点的原始证据。

Refs: #162 T44
