# CR-20261223-462 - 按主文档核实删除提示并支持普通状态消息

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff, references-and-assets |
| Source | UI-TEST #117 v1.3 L162、163、366，#162 复审第 1、3 项 |
| Baseline | b58740e63619474d0b584d42b8690b38abed7183 |
| Author | Codex |

## Summary

按主文档核实删除提示并支持普通状态消息。无同文监测信号时保留原独立原生核验路径。

## Context And Problem

所有框架都有动作标记。旧判定没有关联原生读取所在文档，异框架相同时点的同文事件可能替旧提示作证。同时，正常的普通状态消息因缺成功样式被拦，无法进入计划内独立重查。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs、scripts/interactive.cjs | mainDocument、checks | 在现有监测记录中核对原生读值前后的主文档 |
| scripts/durable_readback.cjs | deletionDocument、currentDeletionNotice | 关联页、步骤和主文档。排除错误和对话框，允许普通状态、消息及 toast |
| scripts/ui_test_core/interactive_projection.py | deletion_document、current_deletion_notice、reconcile_readback | 从原件独立核对当前引用和历史文档依据 |
| references/interactive-exploration.md | v1.3 串行删除 | 主文档绑定与历史兼容边界 |
| tests | interactive、readback_guard、test_readback_replay | 普通提示与异框架、旧节点、未归属、错误时点对照 |

## Decision And Alternatives

复用监听器已记录的文档标识、原生断言与回执。没有新增页面动作。仅同文、仅样式或各框架同时持有的动作标记都无法独立证明本次成功。

## Detailed Change

原生读取前后保存同一主文档索引与 timeOrigin，明确失效时保留未知。旧原件缺字段时核对唯一本页主文档及前后原始文档标识。命中消息须满足原文字段、可见性、唯一新节点、操作和时序要求。主文档旧提示不能由子框架的无归属同文替代。

## Impact Analysis

仅影响两路交互原生删除。准许继续查回之后，仍须核验全部独立查询及同名对照，接口未知保持未知。历史记录、停止和禁止重删保护不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 离线回归 | Python 定向及 Node 脚本 | Python 136、Node 118 + 34 + 5 项通过，保留首次反例失败 | checks/162/review-b58 下 red.log、red-legacy.log、green.log、compat.log |
| 原件复算 | gate.cjs 和 offline.py | ROLE 放行重查资格，FRAME 仍阻断。C162A、FRESH、STALE 均与指定留存投影相同 | checks/162/review-b58/gate.log |
| 独立验证 | runtime-verify | 3 项通过 | checks/162/review-b58/runtime/result.json |
| 敏感信息扫描 | 检查本轮暂存变更行中的凭据模式、外部地址及本机私密路径 | 风险模式匹配 0 | checks/162/review-b58/scan.log |

## Safety And Privacy

只读本地合成页留存资料，测试使用受控输入。无凭据、网络调用、真实客户操作或历史证据修改。

## Risks And Follow-up

现场 FRAME 事件与提示记录相差 3 毫秒。异框架同毫秒误判由离线反例验证。ROLE 旧批次停在第 5 步，没有补写业务结果。候选前向实跑由主代理单独进行。

Refs: #117, #162
