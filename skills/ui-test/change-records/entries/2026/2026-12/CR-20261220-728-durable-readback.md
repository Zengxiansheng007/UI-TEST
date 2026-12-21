# CR-20261220-728 - 按计划只读查回串行写入的持久效果

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261220-V12 #117 方案 A，#140、#141 补充、#142 |
| Baseline | CR-20261220-727 后的本地候选，原 interactive-exploration.md SHA-256 fbbd23cc7f0fa04be3b56eeaca6891b9e3ace04ad5a77fe56c658205521ddf08 |
| Author | Codex |
| Related Records | CR-20261220-727、CR-20261220-141、CR-20261218-719 |

## Summary

已获准的串行写入只派发一次。原件保留写入时的未知结果，按计划连续查回同一对象的持久状态，以独立结论判断后续依赖。

## Context And Problem

写入后首页刷新可能同时产生多个请求。过去缺少可归属的自然写入回执就中止，未能执行原计划中的独立查询。首页标题、点击完成和 HTTP 200 都不足以证明实际效果。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_flow.py | 串行计划 | 核对 readonly_steps 紧跟写入、连续且只读 |
| scripts/interactive.cjs、scripts/durable_readback.cjs | 写入与后续依赖 | 保留原始 unknown，绑定派发、同页读值、对象身份与原件摘要 |
| scripts/ui_test_core/interactive_projection.py | 原件复核 | 核对顺序、受理归属、稳定标识及独立查回，严格限定提示附注 |
| tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | 串行查回 | 覆盖错误对象、候选冲突、身份不符及记录篡改 |
| references/interactive-exploration.md | 显式串行批次、自然响应、即时缺图 | 说明宿主接口、计划内同页查回和停止条件 |

## Decision And Alternatives

按已确认的计划限定只读后续步骤。保留已有自然回执路径。创建和编辑在缺少可归属请求、没有冲突且持久效果已证时可继续。删除还须有唯一明确受理的精确回执，并在完整查询范围内查无。不能以刷新或延迟补图替代原证据。

## Detailed Change

首次派发即占用写入机会。先核写前身份和首次返回，写入记录与末步 reconciliation 分列。主流程按同一页面绑定核验计划、回执、读值、稳定标识和摘要。同一对象改名仍沿用原标识。无授权、查回中断、身份不明、回执矛盾或只读范围变化均停依赖。只有现场核验的完整回执原图能在采集时点对应同对象成功提示，且存在唯一明确受理、独立查回成功和无其他裁决的单一待核提示，才将其列为附注。

## Impact Analysis

适用范围为显式串行 Web 探索。正常关联审批、自动保存、预期拒绝及跨批接续的既有资格保持不变。适配器需实现 writeProof 与 readbackProof，并按项目核查完整对象及删除资格。登记结果不代表实际送达，也不自动消除其他监测异常。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 定向回归 | 本地交互发布测试 | 22 项通过，229 项未选中 | 方案 A 的 acceptance.log，首轮失败另存 |
| 适配器 | 合成样本与通用查回协议对接 | Node 48 项、Python 15 项通过 | 本地 adapter/node-final.log 和 python-final.log |
| 文档候选 | create-skill 变更记录校验、敏感内容和新增链接检查 | 以隔离文档验证记录为准 | docs-only/validation.json |
| 现场 | 两条真实路线及独立审阅 | 未验证 | 本次仅核对离线证据 |

## 方案 A 规格复核后的补充

- 计划及实际执行在每个查回步骤和动作前比对对象。异对象许可、准备步骤或准备动作后换对象均不能派发该动作。
- 写入时固定查询步骤、基础字段和适用的正文摘要。执行时保留查询行、编辑复开字段、操作回执引用和逐步来源，发布时由独立逻辑核对其摘要、运行号、同页绑定、原派发、初始未知 ID、改名和删除后的结果。字段按白名单保留。历史缺证不追认。
- 普通匹配和定制回执均考虑同窗候选，不因响应先后顺序而解除冲突。新增测试登记在 tests/isolated.json。
- 预验证发现初始 ID 为空时错改末步 ID 仍能发布，已加受控反例。预验证日志 red-readback.log、red-guard2.log、red-allowlist.log 和隔离回归 final-js.log、final-py.log 分开保留。仅合成执行，未调用真实页面、设备或模型。

## Safety And Privacy

只被动观察业务网络，不重放请求，不以新批次重置写入次数。变更说明不包含认证材料、私有地址或业务对象原件。未授予模型、页面或手机操作许可。

## Risks And Follow-up

本记录为本地候选，尚待合入同版套件复核。真实项目能否提供唯一业务标识、完整查询及精确删除回执需实测。独立验收、实际 PR 检查和全局安装均未由本文档核验覆盖。

Refs: UIT-WEB-CONSISTENCY-20261220-V12 #117
