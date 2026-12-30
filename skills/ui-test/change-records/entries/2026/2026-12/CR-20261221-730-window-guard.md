# CR-20261221-730 - 同窗写入歧义须在后续导航前停止

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance |
| Source | #117 方案 A，规范复审 S1 |
| Baseline | interactive.cjs SHA-256 75d098388b38f6ada38241d62356ad84f4a57e189a1607b7869c343362823e40 |
| Author | Codex |
| Related Records | CR-20261220-728 / CR-20261220-729 |

## Summary

写入后在同一步继续导航前核对当前窗口的业务歧义。发现冲突时立即停止，保留原始请求和现场。

## Context And Problem

普通写入已有正向响应，随后出现同类未归属请求。过滤后的写入记录未包含候选请求，时间核对仍可通过。跨窗口保护只检查之前的未决响应，原执行器直到当前步骤结束才停止，第三次点击已离开原现场。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs | 当前操作窗口 | 从完整请求集合识别候选和多条匹配 |
| scripts/interactive.cjs | 派发 | 后续动作准备、授权及执行前复查 |
| tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | 合成页面 | 不同时点加入候选请求，校验实际点击、登记、报告 |
| references/interactive-exploration.md | 回执与查回 | 说明当前窗和跨步查回边界 |

## Decision And Alternatives

复用被动监测的现有请求与回执分类。单靠步骤结束时撤销结论不能保留导航前的现场。

## Detailed Change

仅在同一步已认领写入后的后续动作检查当前窗口。Chrome 在最后一次刷新快照后、调用实际工具前同步复查。Midscene 在命中校验完成后复查。保持原有步骤结束时的二次核验和同对象只读查回约束。

## Impact Analysis

不重试写入，不增加业务请求，不放开后续步骤，不改变 V5。冲突时保留未知结果和原有停止证据。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | 合成回执后出现未归属请求 | 导航准备一次，共三次点击，迟至步骤结束才停 | red.log |
| 派发 | 候选分别在准备前、准备中、守卫中、最后快照中抵达及无冲突对照 | 5 项通过 | first-green.log |
| 扩展工作流 | 7 个同窗场景及 6 个原有串行写入和只读查回场景 | 13 项通过 | green.log |
| 交互与查回 | Node 单元测试 | 38 项通过 | node.log |

## Safety And Privacy

本地离线合成数据，未访问真实页面、未调用模型，未更改历史证据。

## Risks And Follow-up

执行器只能对调用前已观察到的歧义阻止调用。已经派发后才抵达的候选仍按原流程停止并保留未知结果，禁止重提。现场和模型调用需另行核验。

Refs: #117 / #140 / #141
