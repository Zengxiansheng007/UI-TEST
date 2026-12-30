# CR-20261223-362 - 排除旧删除提示并核实串行自动保存原入口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff, references-and-assets |
| Source | UI-TEST #117 v1.3 L298、366 与 #162，448973a 复审 Spec 第 1 项、Standards 第 2 项 |
| Baseline | 448973a63eb40f9812ad7dec3d8de3eb415cc948 |
| Author | Codex |

## Summary

排除旧删除提示并核实串行自动保存原入口。保持一次额度和未知写入保护。

## Context And Problem

操作后读到同文不一定说明本次删除成功。原判定在业务结论完成后才排除旧附注。另有自动保存声明只比对来源域，接续时还可能把下一步的入口当作创建依据。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/durable_readback.cjs | anchor | 窗口封口时按原生对象、节点和时间辨认成功提示 |
| scripts/ui_test_core/interactive_projection.py | reconcile_readback | 业务判定前独立检查原始信号，旧记录冲突保留未知 |
| scripts/ui_test_core/interactive_flow.py | authorized | 在计划中按对象绑定原入口 |
| scripts/effect_guard.cjs | effectGuard | 从创建回执保留入口，接续读取核实后的目标 |
| references/interactive-exploration.md | 删除与自动保存 | 补充旧提示消歧和入口要求 |
| tests | readback_guard、test_readback_replay、interactive、interactive_resume、test_interactive | 两路线冲突与正常对照、接续授权 |

## Decision And Alternatives

复用观察窗、原生断言、原计划和创建回执。保留同文其他节点或同屏异常，未引入网络探测、重新派发或重新创建。

## Detailed Change

同文反馈可见时，只有唯一、时刻一致、位于动作之后且不属于其他操作的新成功事件可以消歧。无相关监测事件时仍要求原生断言、操作回执及完整独立查询。串行自动保存按对象核对创建入口原文，包括同源路径。接续按已在原始创建决定和接续范围中验证过的目标核对。

## Impact Analysis

两路线原生删除存在矛盾时停止，原始未知结果仍交付。旧运行证据只读复算。业务查回成功不推断接口受理。自动保存的账号、稳定标识、状态、额度及写前核对继续生效。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 两路离线回归 | Python 定向用例、Node 本地脚本 | Python 143 项，Node 82、33、5 项通过 | checks/162/review-448 下 red.log、red2.log、red3.log、green2.log、resume.log |
| 复算和受控中断 | shadow.py | C162A 原投影一致。受控副本中断，待审 1，未知写入 1，通过 0 | checks/162/review-448/shadow.log |
| 独立运行 | 本地原件与受控样本 | 真实留存记录、同屏错误和旧提示三项通过 | checks/162/review-448/runtime/result.json |
| 敏感信息检查 | 提交 42bc861 新增行扫描 | 高风险匹配 0 | checks/162/review-448/scan.log |

## Safety And Privacy

未触发网页、网络、外部模型或写入。受控副本与旧原件分开保存。

## Risks And Follow-up

候选尚未进行浏览器前向验证或安装。复用 C162A 为只读复算。Midscene 为受控输入。

Refs: #117, #162
