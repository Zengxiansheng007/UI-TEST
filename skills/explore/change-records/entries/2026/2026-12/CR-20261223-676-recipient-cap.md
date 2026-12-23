# CR-20261223-676 - 仅变更接收人时保留更严的本次请求上限

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, references-and-assets |
| Source | #169 复核补充，联合规格 v1.3 第 141、157 行和项目授权需求第 121 行 |
| Baseline | 928d0193cf488c23466cda2f82c648d8bf7ddb98 |
| Author | Codex |
| Related Records | CR-20261223-675 |

## Summary

批准接收人变化未批准提高请求额度。同任务派生的许可沿用更严的上限。

## Context And Problem

旧分支只对新效果及任务许可保留临时收紧。长期许可的请求上限从 10 临时降到 0 后，只更换接收人会立即恢复到 10。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/project_consent.cjs | grant | 从单一对照派生组合时按上限是否更严判断 |
| references/first-consent.md | 项目许可 | 补充改组及下一任务规则 |
| tests/p1_consistency.test.cjs | G005 | 同一夹具覆盖长期、任务两种期限 |

## Decision And Alternatives

继续保留原组合允许的临时提额。对新组合只传递更严的本次限制，避免为每一种字段变化分别设例外。

## Detailed Change

只影响使用已核定对照派生的许可。保留独立对象、已有完整组合和用户指令的硬上限。

## Impact Analysis

Midscene 主流程和 P1 共用登记。长期组合下一任务恢复原长期上限，任务许可在其他任务失效。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 单独验算 | check-recipient.cjs 调用 checkConsent、assertCurrent | 当前任务从 10 修正到 0，下一任务仍为 10 | checks/169/binding/recipient-928d019/results.json、recipient-final/results.json |
| 回归 | node --test --test-concurrency=1 | 19 项通过，原三项额度验算继续通过 | checks/169/binding/red4.log、green4.log、limits-r4/results.json |
| 包检查 | validate_create_skill.py --require-change-records、增量扫描 | 候选无发现，新增行无敏感模式命中 | checks/169/binding/validated4.log、scan4.log |

## Safety And Privacy

使用本机合成数据与本机回环测试接收端，未向外部服务发送请求。

## Risks And Follow-up

未验真实模型、真实业务或独立受信宿主。

Refs: #117, #169
