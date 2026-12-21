# CR-20261214-527 - 跨对话复用同一项目的 Midscene 许可

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T27 |
| Baseline | f50e07c773b3327a9fa8a74d1e803d86d58824b0 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-527 |

## Summary

跨对话复用同一项目的 Midscene 许可

## Context And Problem

仅按单次用户决定核实步骤，临时日志无法跨任务授权。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/first-consent.md、scripts/exploration_stage.cjs、scripts/first_consent.cjs、scripts/project_consent.cjs | T27 | 跨对话复用同一项目的 Midscene 许可 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

两个入口按设备、本机用户与实际项目核对完整组合。用户本次要求限制动作，查询与归档不执行。旧单次决定仍按原范围使用。

## Impact Analysis

仅按单次用户决定核实步骤，临时日志无法跨任务授权。 现通过上述入口统一处理，历史交付保留。

## Integration

合入 #146 与 #151 后，查看项目许可不预留派发。真实执行按本次运行包派发，完整组合沿用原项目引用。无效次数限制不得产生可复用决定。跨入口与重建索引、无效额度反例见 test_first_consent.py 和 T27 sync 系列记录。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_first_consent.py、Node CLI 及 T27 隔离验证记录 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T27 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T27 验证记录。

## Risks And Follow-up

隔离样本及模拟主体，实际设备迁移与宿主身份认证未验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T27
