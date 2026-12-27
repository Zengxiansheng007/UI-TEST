# CR-20261227-743 - 按本次实际写入和提示可见时间核对原图

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #140 双轴复核 |
| Baseline | 2821d82f19932a2aa46a0e5fc0d69dda8325398d |
| Author | Codex |
| Related Records | CR-20261227-741, CR-20261227-742 |

## Summary

采样前后核对同一文档和可见节点，回放时交叉核对业务动作、原件和消失时间。

## Context And Problem

等待提示超时后仍可拍到延后的同文提示。两项断言时间一致也可能共同早于本次写入，或记录在提示已被替换之后。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs、interactive_native.cjs、interactive_monitor.cjs、observer/feedback.cjs、durable_readback.cjs 及 ui_test_core 原生校验与回放 | 原生观察 | 采样前后核对同一文档和可见节点，回放时交叉核对业务动作、原件和消失时间。 |
| references/interactive-exploration.md | 宿主约束 | 说明准备、采样和停止边界。 |

## Decision And Alternatives

优先使用原通道的页面身份和时刻，不增加业务操作。保留原始失败和缺证，避免强制第二个执行者重复观察。

## Detailed Change

写入时缺少监测通道可立即独立观察。已等待超时、失去有效信号或发生跨文档变化时不以新画面补证。为移除和脱离选择器事件记录时刻。删除的提示须晚于本次真实派发，不晚于取帧。同节点已被替换时不再复用。

## Impact Analysis

清理仍需唯一对象、一次确认、新提示、独立查无及无可靠反证。网络仅作被动辅助，未知写入禁止重提。 普通观察及正式 V5 沿用原有规则。

## Validation Evidence

隔离样本、初次失败及回归原件保存在 checks/140/receipt-W04。合成页面使用真实浏览器和 SDK，模型服务为回环替身。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 双路线及回放 | Node 串行测试、Python 定向回归 | Node 353 项、Python 314 项通过 | node-guard5-2.log、replay5-green3.log |
| SDK 1.17.7 串联 | 一次点击、采样、移除、核验与滚动 | 同帧核验后解冻，缺少辅助项仍核下一业务项 | sdk-guard5/trial-2/proof.json |

## Safety And Privacy

仅使用受控页面和合成数据验证。不新增模型接收方、可见范围或业务操作权限，不将凭据写入测试记录。

## Risks And Follow-up

清理仍需唯一对象、一次确认、新提示、独立查无及无可靠反证。网络仅作被动辅助，未知写入禁止重提。 实际业务和模型出口另按 #140 的运管端范围验证。

Refs: #117, #140
