# CR-20261223-673 - 首次增加接收人和模型字段时只问许可差异

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, references-and-assets, downstream-and-handoff |
| Source | UI-TEST #117 #163 #169 |
| Baseline | 76877ab6ea0f70b9725725bfd6144ed90d8014f8 |
| Author | Codex |
| Related Records | CR-20261223-672 |

## Summary

首次新增接收人、模型范围或推理与档位字段时，复核原许可，只问差异。

## Context And Problem

项目许可只接受相同键集。首次增加一个接收人时，已准的十项也被重问。混合答复按旧字段投影，新增的独立字段被丢弃。首次许可提示还可能把任务期限显示为项目期限。见联合规格 v1.3 第 140 行与 N30。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/project_consent.cjs | baseline、record | 保留全部原字段，复核新增值，分开处理新增接收人与模型字段 |
| scripts/first_consent.cjs | 许可差异 | 提示原有任务期限 |
| references/first-consent.md | 项目许可 | 说明新增、反向删除和期限 |
| tests/p1_consistency.test.cjs | added field、N30 | 首增、混合选择、拒绝、撤销、逆向和任务隔离 |

## Decision And Alternatives

在现有单一组合匹配器处理首次增加，保持项目、环境、入口、模块、效果、对象一致，禁止反向丢弃字段。每个新增字段仍需独立来源。

## Detailed Change

原字段完整存在才可用作基线。选择及执行阶段复用这一规则。新增接收人可独立保留。首次所需模型字段按同一有效期限完整核准后才进入对应组合。原任务许可不提升为长期许可。

## Impact Analysis

项目内首次授权和 P1 共用核对。原件、撤销、使用次数、业务动作及外发规则不修改。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 受控回归 | node --test 筛选 added field、N30 和关联反例 | 三次失败复现后 8 + 1 项通过 | checks/169/fields/green2.log、n30.log |
| 包与扫描 | validate_create_skill.py --require-change-records 及新增行扫描 | 候选无发现，敏感字段命中 0 | checks/169/fields/validator.log、scan.log |

## Safety And Privacy

仅本地虚构数据及页面替身，无模型或网络调用。未接触真实客户业务。

## Risks And Follow-up

定向验证仅说明本地候选行为。真实对话、宿主核验和外发权限另审。

Refs: #117, #163, #169
