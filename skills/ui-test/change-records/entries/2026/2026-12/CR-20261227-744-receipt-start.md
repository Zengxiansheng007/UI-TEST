# CR-20261227-744 - 以写入前的文档和监听状态核对即时帧

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #140 复审中的换页和旧提示反例 |
| Baseline | 19b484851c8e1aeed355eeee5b2cf830803a6503 |
| Author | Codex |
| Related Records | CR-20261227-743 |

## Summary

将即时核验绑定到写入前的文档和动作。原生回放检查动作原件及同文旧提示。

## Context And Problem

只在写入后判断监听状态，可能将重载后的空通道视为原先没有监听。页面保留同文成功提示时，其他消息也可能触发旧值采样。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs、interactive_monitor.cjs | 写入入口 | 在写入前记录动作、页面和通道。监听中断后不补采。 |
| scripts/ui_test_core/native_results.py | 原生回放 | 核对最终动作原件和可归属的新节点。 |
| references/interactive-exploration.md | 瞬时提示 | 补充独立采样的前提和回放要求。 |

## Decision And Alternatives

以当前写入前后的主文档和节点为依据。对缺少监测的场景允许原生即时观察，保留监测缺口，不增加第二次写入。

## Detailed Change

起初无通道时仍要核实同一文档。写入后丢失通道或更换文档会停止即时取证。旧同文消失后，独立的新节点按新的时刻核实。回放缺最后动作时不认可即时结论。

## Impact Analysis

限显式声明的 Midscene 即时核验。普通字段、Chrome 和正式 V5 沿用原规则。

## Validation Evidence

离线合成记录在 checks/140/receipt-W04。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 窗口与归属 | Node 定向复验 | 3 项通过 | green-window6.log |
| 缺动作、旧提示与删除时钟 | Python 原生与回放 | 319 项通过 | replay-green6.log |

## Safety And Privacy

不扩大原权限、审核数据或外部影响。沿用原有认证隔离。测试仅用合成内容。

## Risks And Follow-up

现场提示与实际模型判断按本次运行单独验证。写入结果未知时只读核实，禁止重复提交。

Refs: #117, #140
