# CR-20261213-505 - 查回关联用例实际观察到的迟到回执

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | review |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T05 |
| Baseline | 35f672703da7c7a9e8639759d57d1afea75ec17c |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-505 |

## Summary

查回关联用例实际观察到的迟到回执

## Context And Problem

按原用例查找观察步骤，使批末复核丢失另一用例的迟到响应。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、scripts/anomaly_review.py、tests/test_anomaly_review.py | T05 | 查回关联用例实际观察到的迟到回执 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

通过关联计划、双方 Packet、尝试身份和原动作回执核实真实观察位置与事件指针。冲突时不采用同名步骤。

## Impact Analysis

按原用例查找观察步骤，使批末复核丢失另一用例的迟到响应。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_anomaly_review.py 及 T05 实际迟到拒绝的标准发布入口。 |
| 结构与记录 | validate_create_skill.py skills/review --require-change-records | 见分票验收 | T05 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T05 验证记录。

## Risks And Follow-up

隔离验证。实际项目执行、分发与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T05
