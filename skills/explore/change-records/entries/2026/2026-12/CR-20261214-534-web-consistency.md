# CR-20261214-534 - 按任务在模型发送前核对请求和费用上限

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T34 |
| Baseline | 0f149e44f894196793cd5ff0f148eecee9e5e8a2 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-534 |

## Summary

按任务在模型发送前核对请求和费用上限

## Context And Problem

独立调用与标准入口未沿用请求上限，交互式重入可丢失先前上限，事后估算无法约束支出。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/exploration_stage.cjs、scripts/first_consent.cjs、scripts/model_destination.cjs、scripts/page_actions.cjs、tests/model_destination.test.cjs | T34 | 按任务在模型发送前核对请求和费用上限 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

同一任务按逐次发送记录可用量。传输前核对已用尝试和上限，含主备与失联，无法保证费用或重试边界则停下并提供选项。保留默认无总次数上限及既有写入保护。

## Impact Analysis

独立调用与标准入口未沿用请求上限，交互式重入可丢失先前上限，事后估算无法约束支出。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | model_destination.test.cjs 与 test_first_consent.py，T34 本机 SDK 和受控接收记录，详见验收记录。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T34 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T34 验证记录。

## Risks And Follow-up

未使用真实费用和外部模型。依赖准确的项目与任务标识、完整历史和受控 SDK。未验证宿主强制边界或全局安装。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T34
