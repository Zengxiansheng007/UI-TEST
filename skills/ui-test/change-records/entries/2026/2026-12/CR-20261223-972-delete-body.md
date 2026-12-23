# CR-20261223-972 - 区分删除响应读取超时与非法正文

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | #117 v1.3 W027、#162 AC1、AC4 规格复审 |
| Baseline | 53fcfc4ed49890bb0ff4cb653d4fe72d2de4ec1e |
| Author | Codex |
| Related Records | CR-20261223-969 |

## Summary

收到响应头后再出现明确传输超时，按同一请求核对正文状态。读取失败或缺少受理判定时保留接口未知。

## Context And Problem

读取和分类共用异常处理，正文不可读时被当成非法。另一个顺序中，迟到分类已将原行标为 late，超时判断只看 missing，导致同一组事件的结论随到达顺序变化。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs | response、requestfailed、snapshot、checkpoint | 分开读取和分类错误，独立记录超时，说明等待后的检查时点 |
| tests/readback_guard.test.cjs | 删除监听 | 四个收尾时点、两种顺序、错误对照、微任务进入 |
| tests/test_readback_replay.py | 查回与迟到响应复算 | 区分无响应头、200 与 409，覆盖收尾及下一步 |

## Decision And Alternatives

只在监听内存中记录同一请求的读取异常。缺少明确超时时不放宽读取失败，取得非法内容、分类异常、拒绝或冲突时保留原判。复用现有发布字段，不增设历史格式。

## Detailed Change

无论传输超时在正文读取失败之前或之后到达，都保留传输失败、超时标记、状态码和缺失分类。已签收原件不动。即使 flush 队列为空，等待它时其他微任务仍能送达响应，因此快照和非末次检查在继续执行的当次任务内复查队列。

## Impact Analysis

原生删除仍须满足唯一对象、本次提示及同路线完整查回。受理未知不授权其他动作，未重提写入。两路发布复算按原有字段可识别此时序，无需变更发布代码。

## Validation Evidence

本地原件位于 checks/accept-9c/body162。使用原隔离页记录的内存副本，复用 JS 事件并将事件时间对齐原记录的收尾时点。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线复现 | 受控响应事件、定向 Node 测试 | 36 项中 9 项误停，新增 8 组均失败 | body-red.log、headers-red.log |
| 监听 | node --test --test-concurrency=1，四份文件 | 236 通过，独立 36 项无失败 | final-node.log、final-body.log |
| 复算 | pytest test_readback_replay.py | 270 通过 | final-python.log |
| 批次 | final-projection.py 逐条复算两路 12 种收尾事件 | 24 项符合预期 | final-projection.log |
| 候选校验 | validate_create_skill.py 普通及 --require-change-records、增量扫描 | 结果见原件 | structure.log、records.log、scan.log |

## Safety And Privacy

仅保留原有分类和状态码。正文、报错内容和额外标识不出监听器。未调用外部模型、联网、写入业务系统、更新安装或发布。

## Risks And Follow-up

仅离线候选验证，未在真实现场制造响应中断。独立复核与宿主验收另计。

Refs: #117、#162
