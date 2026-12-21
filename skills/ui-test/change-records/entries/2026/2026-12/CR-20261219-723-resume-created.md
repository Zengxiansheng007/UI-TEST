# CR-20261219-723 - 从同一任务已核实的创建结果接续

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.1 局部异常与重复写入限制 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a 及原候选副本 |
| Author | Codex |
| Related Records | CR-20261219-722 |

## Summary

绑定同一任务的已核实创建，移除已用许可，只记录剩余效果。

## Context And Problem

已受理创建后的独立筛选失败，重放将导致重复写入，只传剩余步骤又缺少对象的创建来源。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs、scripts/effect_guard.cjs | 执行和写入前 | 复核接续来源及原目标 |
| scripts/ui_test_core/interactive_flow.py、scripts/ui_test_core/workflow.py | 授权 | 限制执行器、接续对象与实际写入顺序 |
| scripts/ui_test_core/interactive_publish.py、scripts/ui_test_core/interactive_projection.py | 交付 | 恢复原始身份并保留来源 |
| references/interactive-exploration.md | 串行批次 | 写明接续前提、字段与拒绝条件 |
| tests/interactive_resume.test.cjs 及 Python 回归 | 独立模拟 | 核对原始身份、后续写入与封存 |

## Decision And Alternatives

沿用 explore 的原始登记和已封存证据。另开任务无法核实已用额度，重做已成功动作会影响业务。

## Detailed Change

Midscene 显式串行交互批次中，若先前仅完成一次创建，随后在无写入的步骤停止，可用原项目和任务进入新的执行批次。先核对已封存的原始交互记录、单次成功回执与写入登记。在 scope.resume_create 中引用原 run_id、dispatch_ref、step_id、write、object、subject、account、identity。subject 必须是当时的完整名称，identity 是同页独立读取的稳定标识。此引用本身不提供写入许可。

在原用例和剩余步骤的顺序内保留必要的登录、导航与唯一对象核查。移除已用创建许可及对应动作和决策。只为剩余写入登记新回执。每次写入前重新核对原件，同页校验操作账号、当前名称与目标状态，删除前再核对原始标识。封存时保留 batch.resume_create 及原步骤来源。缺原件、未知结果、重复效果、错误账号或身份、目标不唯一、授权变化时停止关联写入。其他执行器不接受此接续引用。

## Impact Analysis

只影响带接续引用的 Midscene 串行交互任务。已有用例、未接续的首次创建顺序与 Chrome 授权保持原约束。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 写入核对 | node --test --test-concurrency=1 | 37 项通过 | 覆盖同身份续跑和原件异常拒绝 |
| 许可和封存 | pytest 交互接续定向测试 | 18 项通过 | 核对同任务、原件、对象和写入顺序 |

## Safety And Privacy

仅使用合成材料验证组件，真实业务验收独立记录。原始账号和业务目标只保存在获准的本地记录内，认证凭据不进入接续内容。

## Risks And Follow-up

仅覆盖单次成功创建且后续步骤无新增效果的情形，不能用于未知结果或跨任务重放。需配套使用可核实原始记录的 explore 版本。

Refs: #117，CR-20261219-722
