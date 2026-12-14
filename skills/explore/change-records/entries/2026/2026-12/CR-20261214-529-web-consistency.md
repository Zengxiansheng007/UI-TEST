# CR-20261214-529 - 按实际运行包复核并绑定 Midscene 每次派发

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T29 |
| Baseline | 3a32228b9f4dbc5e5de52ebd60075deecab5663d |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-529 |

## Summary

按实际运行包复核并绑定 Midscene 每次派发

## Context And Problem

旧交互入口锁定整包且标准入口换号可启动未复核的变更脚本。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/attempt_binding.cjs、scripts/exploration_stage.cjs、scripts/first_consent.cjs、scripts/linked_stage.cjs、scripts/page_actions.cjs | T29 | 按实际运行包复核并绑定 Midscene 每次派发 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

核对执行者与实际文件、动作及输入。按尝试保留独立引用、原用户决定、版本和启动证据。已占用的效果不会随技术修复清零。

## Impact Analysis

旧交互入口锁定整包且标准入口换号可启动未复核的变更脚本。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_attempt_binding.py、test_first_consent.py、交互入口与 T29 验收日志 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T29 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T29 验证记录。

## Risks And Follow-up

隔离验证。实际项目执行、分发与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T29
