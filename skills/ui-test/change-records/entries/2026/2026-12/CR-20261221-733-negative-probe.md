# CR-20261221-733 - 区分负向操作缺证与页面回读通过

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117 联合规格的实际动作及判定一致性 |
| Baseline | ce5b745c62da7aa4b7d84a9d7d87f88669183e53 |
| Author | Codex |
| Related Records | CR-20261221-731 / CR-20261221-732 |

## Summary

计划明确要求尝试负向交互时，静态回读与交互尝试分别计证。

## Context And Problem

受控样本复现可选点击跳过后，未改变的页面状态仍使整步显示通过。禁用控件的状态本身不能证明执行过切换尝试。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_flow.py | operations | 负向声明仅可指向当前非写入步骤的唯一可选点击 |
| scripts/ui_test_core/interactive_projection.py | project | 保留独立读值与既有失败，对未尝试项记录证据不足 |
| references/interactive-exploration.md | Negative interaction evidence | 说明执行证据和声明范围 |
| tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | 负向交互 | 声明校验、跳过、实际点击和报告重开 |

## Decision And Alternatives

仅对冻结计划指定的动作检查是否执行。普通可选导航仍可安全跳过。未强制点击禁用控件，未插入额外动作。

## Detailed Change

重开和首次生成报告均由原动作重新判定。若指定动作被跳过，仅将原本的通过改为受阻，同时报告证据不足。实际失败优先。后续安全步骤按原依赖继续。

## Impact Analysis

保留原计划权限、单次派发、业务回读及历史流程。旧计划未声明此字段时语义不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 初始复现 | 合成报告未尝试负向点击 | 已复现误判 | red-adjusted.log |
| 定向回归 | python -B -m pytest -o pythonpath=scripts tests/test_interactive_publish.py -k negative_probe | 10 项通过 | green.log 中三种执行分支和七种无效声明 |
| 报告重开 | 合成列表及字段 | 通过 | 回读保留，未尝试步骤受阻，后继用例完成 |

## Safety And Privacy

使用合成页面和字段值，无新增业务权限、外发或认证材料。重开报告时不派发操作。

## Risks And Follow-up

真实设备和业务验收单独核对。没有执行负向操作的历史批次不能按新判定追认成功。

Refs: #117
