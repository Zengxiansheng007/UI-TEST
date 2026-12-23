# CR-20261224-283 - 删除成功提示对齐当前监测原件时点

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UI-TEST #140、#162 本次删除提示和原始监测 |
| Baseline | e0efedb0f2848b353dfd6ec32c8c5ae3f7d9e0ba |
| Author | Codex |
| Related Records | CR-20261223-462、CR-20261224-282 |

## Summary

删除操作原生核验后可向站点交付同一主文档的唯一提示事件时点。保留原件与提交证明逐毫秒对齐的核验。

## Context And Problem

浏览器监听新节点，辅助读取稍后才观察到同一条消息。原先站点只能用自己读到的时点。双路线样本中第二个时间晚七毫秒，均在查回前被拒绝。

## Sections Changed

- scripts/durable_readback.cjs 复用提示节点与所属文档校验，区分实时采样和交付原件。
- scripts/interactive_monitor.cjs 和 scripts/interactive.cjs 在原生删除时只将匹配的时间和已断言消息传给 writeProof。
- tests/readback_guard.test.cjs 在既有双路线删除场景中覆盖独立读取时差和拒绝样本。

## Decision And Alternatives

引用原始 wall_ms。项目侧可保留辅助观察另行核实。禁止将窗口改成近似匹配，禁止仅凭接口或旧消息认定删除。

## Detailed Change

host.writeProof 第五参仅在原生删除时提供。唯一当前事件返回 {message, at}，不符合时为 null。动作回执、原生核对角色、成功原文、步骤、主文档、时序和新节点都须一致。既有四参函数继续工作。最终查回和独立重放校验未放宽。

## Impact Analysis

Midscene 和 Chrome 两路共用相同时点来源。其他写入不传附加参数。网络回执无法归属时仍须独立判断后续查回、同名保留及业务结果。

## Validation Evidence

- clock-red.log 双路线 2 项复现，clock-green.log 对应 2 项通过。
- clock-target.log 214 项 Node、clock-cross-node.log 34 项监测及交互、clock-cross-py.log 273 项独立重放和关联回归通过。
- 测试覆盖旧节点、异页、异步骤、子框架、非当前来源、断言失败、时间漂移及并存事件。

## Safety And Privacy

仅用内存中的被动监测数据。第五参不交付其他页面内容或业务身份。未派发真实浏览器、设备、模型、网络动作或写入。

## Risks And Follow-up

实际提示过短而未获得独立原生断言，仍须判作证据不足并禁止重提。本地样本只验证技术行为。
