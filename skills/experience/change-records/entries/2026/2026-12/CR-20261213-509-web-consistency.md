# CR-20261213-509 - 两条探索路线按批复核与限定引用

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | experience |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / downstream-and-handoff / references-and-assets / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T09 |
| Baseline | e5e71c36e6dbe6125a96c51380cf6e3d199afa68 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-509 |

## Summary

两条探索路线按批复核与限定引用

## Context And Problem

Chrome 独有的阶段查回导致 Midscene 待审组无法通过已登记报告、项目和主入口查回。原引用未核对回读冲突。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/anomaly-experience.md、scripts/anomaly_experience.py、tests/test_anomaly_experience.py | T09 | 两条探索路线按批复核与限定引用 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

依登记身份定位本批，重放逐次答复和有效统计，按原件与当前报告版本刷新。仅明确记住且环境、预期、证据均相符时提供跨批参考。

## Impact Analysis

Chrome 独有的阶段查回导致 Midscene 待审组无法通过已登记报告、项目和主入口查回。原引用未核对回读冲突。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | T09/实现与回归.md。双路线四例、单例多项、重开、目录查回、跨批正反例及报告版本。 |
| 结构与记录 | validate_create_skill.py skills/experience --require-change-records | 见分票验收 | T09 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T09 验证记录。

## Risks And Follow-up

仅隔离合成输入，未接入客户业务或安装到全局。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T09
