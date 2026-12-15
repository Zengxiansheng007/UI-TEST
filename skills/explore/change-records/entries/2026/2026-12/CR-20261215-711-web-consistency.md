# CR-20261215-711 - 按原授权、两份预留和调用顺序只读对账

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审 |
| Baseline | 772445335ba60018069e889296098cd0c82ca03b |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-711 |

## Summary

按原授权、两份预留和调用顺序只读对账

## Context And Problem

同网址切换项目或缺失原件时可能继续核对，交互恢复丢失返回点，关联许可不足后独立例可能读错页面。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/attempt_binding.cjs、scripts/exploration_stage.cjs、scripts/reconcile.cjs、tests/linked_stage.test.cjs | #117 集成复审 | 按原授权、两份预留和调用顺序只读对账 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

探索入口保存原范围、交互顺序、调用关系和预留摘要。对账核对任务与项目原件并过滤已执行步骤。关联用例未获准时，独立例必须在自己的新窗口执行。主入口补充实际交接到独立对账的受控测试。

## Impact Analysis

同网址切换项目或缺失原件时可能继续核对，交互恢复丢失返回点，关联许可不足后独立例可能读错页面。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | CR-20261215-711。主入口 test_attempt_binding.py 核对 POC、交互顺序和原始预留。独立入口 linked_stage.test.cjs 核对窗口、断线和缺件。另见本轮结构、记录与受控运行验证。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | #117 集成复审 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 #117 集成复审 验证记录。

## Risks And Follow-up

仅本地受控样本，主入口仅改测试与记录。旧独立尝试缺少范围、交互尝试缺少关联顺序时不自动恢复。未执行真实模型、真实业务、独立宿主认证或安装。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审
