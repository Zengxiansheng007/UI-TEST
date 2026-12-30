# CR-20261219-724 - 对账后完成从未派发的原动作

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.1 局部异常与重复写入限制 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a 及原候选副本 |
| Author | Codex |
| Related Records | CR-20261219-723 |

## Summary

同时验证原创建和未派发证明，核对每次状态及最终对象。

## Context And Problem

在定位传输失败后，原始任务已经占用单次许可。若缺少原件对账就继续，有重复提交风险。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_flow.py、scripts/ui_test_core/workflow.py | 授权 | 限制执行器、接续对象与实际写入顺序 |
| scripts/ui_test_core/interactive_publish.py、scripts/ui_test_core/interactive_projection.py | 交付 | 恢复原始身份并保留来源 |
| references/interactive-exploration.md | 串行批次 | 写明接续前提、字段与拒绝条件 |
| tests/test_interactive.py、tests/test_interactive_publish.py | 独立模拟 | 核对原始身份、后续写入与封存 |

沿用 CR-20261219-723 的 scripts/interactive.cjs、scripts/effect_guard.cjs 与 tests/interactive_resume.test.cjs。本次在仓库 tests/isolated.json 及 tests/test_isolated_runner.py 补充该组接续测试的固定选择。

## Decision And Alternatives

沿用 explore 的原始登记和已封存证据。另开任务无法核实已用额度，重做已成功动作会影响业务。

## Detailed Change

仅支持同一 Midscene 显式串行任务，且已通过 resume_create 核实原创建。若后续另一对象的首个创建动作在模型传输失败时终止，须同时核对原始派发账本、SDK 原件、业务请求与只读回查。仅定位失败、操作取消且无起止时刻、没有发起业务请求、原对象存在且目标完整查询无记录时，才可通过配套的 explore 原件核验。只有空列表、只有失败截图或只有传输故障均不足。仍有疑点时保留停点，不重提。

scope.resume_cancelled 只引用前次 run_id、dispatch_ref、step_id、write、subject、check 及其 sha256。必须保留原任务与已占用的额度。同一目标、同一意图、同一原始许可只允许一次未派发动作接续。原始停止及未知标识不变，后续绑定到新批次。核对前次派发、同页账号、标题、写前状态及原有对象的稳定标识，在删除前重新核对各自的创建证明。

## Impact Analysis

只影响带接续引用的 Midscene 串行交互任务。已有用例、未接续的首次创建顺序与 Chrome 授权保持原约束。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 防漏清单 | pytest test_checked_selection | 先失败后通过 | 纳入接续测试 |
| 许可和封存 | pytest 交互接续定向测试 | 43 项通过 | 核对同任务、原件、对象和写入顺序 |

## Safety And Privacy

仅使用合成材料验证组件，真实业务验收独立记录。原始账号和业务目标只保存在获准的本地记录内，认证凭据不进入接续内容。

## Risks And Follow-up

仅限配套原件证明从未派发的情形，不能用于未知结果或跨任务重放。需配套使用可核实原始记录的 explore 版本。

Refs: #117，CR-20261219-723
