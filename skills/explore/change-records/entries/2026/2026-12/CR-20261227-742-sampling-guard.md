# CR-20261227-742 - 准备视口时固定业务页面和对象

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #140 双轴复核 |
| Baseline | 2821d82f19932a2aa46a0e5fc0d69dda8325398d |
| Author | Codex |
| Related Records | CR-20261227-740, CR-20261227-743 |

## Summary

定位前固定标签页、地址和文档，逐项检查业务对象、授权及 SDK 任务。

## Context And Problem

宿主定位期间同源换页、文档重载或对象变化可能让旧目标带入新画面。单个辅助字段缺少视口还会影响后续安全核对。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/model_viewport.cjs、native_results.cjs | 原生观察 | 定位前固定标签页、地址和文档，逐项检查业务对象、授权及 SDK 任务。 |
| references/exploration-delivery.md | 宿主约束 | 说明准备、采样和停止边界。 |

## Decision And Alternatives

优先使用原通道的页面身份和时刻，不增加业务操作。保留原始失败和缺证，避免强制第二个执行者重复观察。

## Detailed Change

准备回调前后复核本步及原受信页面。模型出口再次检查绑定。仅受信宿主明确报告辅助字段不可见，且授权、页面及动作仍可核对时，才将此项记为未执行并继续。

## Impact Analysis

页面或对象变更时不得发送新画面。辅助字段缺证不能变成通过。 普通观察及正式 V5 沿用原有规则。

## Validation Evidence

隔离样本、初次失败及回归原件保存在 checks/140/receipt-W04。合成页面使用真实浏览器和 SDK，模型服务为回环替身。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 双路线及回放 | Node 串行测试、Python 定向回归 | Node 353 项、Python 314 项通过 | node-guard5-2.log、replay5-green3.log |
| SDK 1.17.7 串联 | 一次点击、采样、移除、核验与滚动 | 同帧核验后解冻，缺少辅助项仍核下一业务项 | sdk-guard5/trial-2/proof.json |

## Safety And Privacy

仅使用受控页面和合成数据验证。不新增模型接收方、可见范围或业务操作权限，不将凭据写入测试记录。

## Risks And Follow-up

页面或对象变更时不得发送新画面。辅助字段缺证不能变成通过。 实际业务和模型出口另按 #140 的运管端范围验证。

Refs: #117, #140
