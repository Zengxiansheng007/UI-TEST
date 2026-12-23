# CR-20261224-282 - 删除前串联可见行和本轮稳定标识

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UI-TEST #140 真实同轮删除条件、#117 v1.3 唯一归属和独立重查 |
| Baseline | e1db750e6f5faab98e9ab237a1c98272f56cf740 |
| Author | Codex |
| Related Records | CR-20261224-281、CR-20261223-964 |

## Summary

对列表未显示稳定标识的同轮对象，删除前把可见行与本轮创建、改名记录以及当前独立定位查询关联。运行时和封存重放分别核对。原有列表直接显示标识的路径不变。

## Context And Problem

创建时可见身份可能是首发时间。仅凭同分钟不能区分行。旧流程在原生核验后直接把可见字段与业务标识比较，可能在删除已派发后才发现两者含义不同。

## Sections Changed

- scripts/visible_identity.cjs、scripts/ui_test_core/visible_identity.py 维护同轮可见记录与持久标识的独立绑定。
- scripts/interactive.cjs、scripts/effect_guard.cjs 和 scripts/durable_readback.cjs 在写入前复核查询来源及对象。
- scripts/ui_test_core/interactive_projection.py 从封存记录核实同一条链。
- tests/visible_identity.test.cjs、tests/test_visible_identity.py 覆盖跨项目、旧轮、同分钟、混淆和缺失证据。

## Decision And Alternatives

保留原有直接标识比较。仅在明确提供 selection 时检查选中行全量结果与原生查询回执。时间、标题或单个历史查回均不足以判定为同一对象。

## Detailed Change

适配器提供同页可见标题、时间和被动查询结果，包含本轮编号、查询步骤、操作引用、完整性、顺序对应的标识和业务行。创建及改名必须先完成持久查回。按项目请求、计划、页面、原题、当前题、来源、类型、归属、发布时间和稳定标识关联。多条复合字段一致、未完成查回、当前查回错配时不得执行此次确认。

## Impact Analysis

适用真实 Midscene 同轮串行写入，单独恢复段不继承本轮绑定。确认后仍须本次成功提示、后续完整查无和同名项未变。接口归属未知单列。

## Validation Evidence

- 新增 12 项 Node 身份校验及既有查回测试共 206 项通过。
- Python 重放、原生顺序和身份校验共 273 项通过。保留新增校验的失败记录。
- 同轮写入、改名和删除在受控技术样本中另行核查。

## Safety And Privacy

不注册额外请求，不读认证值。使用既有受限业务原值清理后记录。测试仅含虚构行。没有创建全局授权或安装。

## Risks And Follow-up

真实页面、设备、原生模型与外部输入均由现场按实际包核对。未完成现场前不认定整票通过。
