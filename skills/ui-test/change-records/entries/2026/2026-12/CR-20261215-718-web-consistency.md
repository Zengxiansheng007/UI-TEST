# CR-20261215-718 - 修正交互反馈测试句柄的收尾参数

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T22 |
| Baseline | 76c73432290eced569cf4a5ff967a47d4d358447 |
| Author | Codex |
| Related Records | #139 受 CR-20261215-715、CR-20261215-716 影响 |

## Summary

修正交互反馈测试句柄的收尾参数

## Context And Problem

测试句柄遗漏 evaluate 的可选入参，结束扫描时无法传递 selector 和 finalScan，误报提示时段缺失。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/feedback_handle.cjs、tests/interactive.test.cjs、tests/interactive_non_dispatch.cjs | T22 | 修正交互反馈测试句柄的收尾参数 |

## Decision And Alternatives

复用现有反馈选择测试中双参数句柄的实现。保留生产端的许可复查、末次扫描控制和缺证判断。

## Detailed Change

交互监测、回执窗口与发布样本共用传参正确的测试句柄。回执窗口在正常收尾时另核对观察结束时间。保留延迟回执、瞬时提示独立留图、停止复核与防重原断言。

## Impact Analysis

测试句柄遗漏 evaluate 的可选入参，结束扫描时无法传递 selector 和 finalScan，误报提示时段缺失。 本次只改测试，生产监测和历史交付均保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 节点测试 interactive 22 项、反馈 8 项、撤销与同页导航 7 项，发布回归 7 项。离线 Chromium 正常、检测、撤销 3 组。详见 T22/v11/repair-feedback 的实施与回归记录。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T22 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T22 验证记录。

## Risks And Follow-up

受控样本只覆盖本地交互反馈。完整清单、实际 PR 和现场验收另验。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T22
