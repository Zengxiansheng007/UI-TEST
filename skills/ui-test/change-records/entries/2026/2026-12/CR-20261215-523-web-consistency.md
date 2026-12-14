# CR-20261215-523 - 核对关联受理的合并原文与焦点按键的独立本地取图

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T23 |
| Baseline | 52c636a8872586bdaba65e462d4f6dd1dc5a1040 |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-523 |

## Summary

核对关联受理的合并原文与焦点按键的独立本地取图

## Context And Problem

同一表格单元显示名称和编号时只比名称会误停。真实 SDK 处理无需定位的回车仍要在授权页面本地取图。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md、scripts/effect_guard.cjs、scripts/interactive.cjs、tests/interactive_name_id.test.cjs | T23 | 核对关联受理的合并原文与焦点按键的独立本地取图 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

首次关联受理可声明严格斜线分隔的数字编号，整格按原文精确回读。POC 焦点回车单独核对本步许可与页面，继续核实光标，仅供 SDK 本地取图，无网络传输权限。

## Impact Analysis

同一表格单元显示名称和编号时只比名称会误停。真实 SDK 处理无需定位的回车仍要在授权页面本地取图。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | interactive_name_id.test.cjs、local_enter.test.cjs、受影响的交互与模型入口回归，另见 T23 v11 隔离回环浏览器记录。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T23 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T23 验证记录。

## Risks And Follow-up

本机合成验证，受控模型回执。实际项目和同版双检单列，不作为独立强制边界。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T23
