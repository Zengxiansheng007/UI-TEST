# CR-20261228-955 - 撤销后停止采集，绑定本轮审批并核对原稿查询

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | safety-and-governance, scripts-and-validation, references-and-assets, downstream-and-handoff |
| Source | #117 v1.4 #195 T55 W034、W024–W026、W031、N06、N10、N29 |
| Baseline | 3e9874956c8d7769871420bdf497a52d3230368a |
| Author | Codex |
| Related Records | CR-20261228-855、CR-20261228-857 |

## Summary

复审发现补读之后的许可失效未覆盖异常取图路径，查询可漏配，旧 P1 引用缺少核对。

## Context And Problem

两路原探针重现撤销后采图与复核、遗漏触发清单、伪装抵达动作和跳过历史查询读值。合成现场的最近边缘滚动使底边超出 0.3125 像素。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs、scripts/limited_read.cjs | 主入口及原生核验 | 许可锁存、单次居中、前缀查账和当前读值 |
| scripts/ui_test_core/interactive_flow.py、interactive_native.py、limited_read.py、chrome_continuation.py | 运行登记 | 新计划和 P1 审批核验，保留历史重开 |
| scripts/ui_test_core/interactive_projection.py | 原件复读 | 历史派发与本次新增分别计数 |
| tests/native_stop.test.cjs、test_native_interactive.py、test_interactive.py | 两路回归 | 限权、拒绝、查询、报告、封存与预约 |
| references/interactive-exploration.md | 临场最少只读 | 宿主、审批与回执约定 |
| scripts/ui_test_core/task_progress.py、chrome_continuation.py、interactive_flow.py | 与 #197 交叉核对 | 仅对已封存前段回读使用旧版资格。新段批准快照仍绑定本轮计划和许可，原授权内容不变。集成检查见 checks/integrate/195-fix-*。 |

## Decision And Alternatives

复用 savePage 的同步许可检查和原请求文件绑定。保留严格几何及页面身份检查，不放宽可见性阈值。

## Detailed Change

失效后停止相关动作和传输，保留缺图原因。已派发查询只复读当页，准备动作另核用途。新增 P1 批准快照由宿主提供并与本轮计划及项目、选择原件比对。

## Impact Analysis

保留 P0 普通观察和封存材料。新原生查询、P1 请求及宿主适配器须按更新后的契约提供实际依据。两路仍使用各自原生执行器。

## Validation Evidence

本机证据位于 checks/195-r2，离线样本与现场分开。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | 复审探针与新增回归 | 确认原故障 | red.log、query-red.log、p1-red.log、proj-red.log、query-revoke-red.log |
| 两路受控样本 | node --test --test-concurrency=1 | 229 项通过 | regression-node.log |
| 登记和报告 | pytest 复开核对 | 扩大回归 237 项与另加的主入口 10 项通过 | proj3.log、regression-py.log、p1-flow.log |
| 候选包 | validate_create_skill.py --require-change-records | 候选检查 P0、P1、P2 各 0 项 | skill.log |

复审原探针的初始与修复后调用轨迹分别保存在 d01a6312-0091-4b7b-bd44-e41cbd8cbaea 和 6feab831-2f3a-4de9-93f9-1f33899d277c。两路撤销无取图和复核，原查询仅核现有结果，无新动作。

## Safety And Privacy

仅合成替身，未调用浏览器、外部模型或真实业务。变更增量敏感信息扫描无命中，详见 scan.json。

## Risks And Follow-up

受信宿主需核实授权原件与真实账本，快照本身不能授予权限。真实页面和模型另验，未发布、安装或签发宿主验收。

Refs: #117, #195
