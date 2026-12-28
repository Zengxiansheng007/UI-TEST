# CR-20261228-855 - 同页补读归回原判据并核对查询次数

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.4 T55 #195 W034 |
| Baseline | 2f6b17f94badd9a9c7e127a7e7000e9c570fed03 |
| Author | Codex |
| Related Records | CR-20261224-724 |

## Summary

在交互探索主入口核对原观察、剩余许可、原稿查询和本次派发，保留每项补读的依据。

## Context And Problem

旧入口无法在两路统一阻止越权补读，原稿只许一次的组合查询也可被额外触发。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs、scripts/limited_read.cjs | 原生读值与派发前 | 同页恢复并阻止重提 |
| scripts/ui_test_core/interactive_flow.py、interactive_native.py | 原稿核对 | 逐项限制批准和查询 |
| scripts/ui_test_core/limited_read.py、interactive_projection.py | 原步骤投影 | 检查动作归属、计次、时点和读值 |
| references/interactive-exploration.md | 宿主契约 | 记录现有范围、只读边界、原件与缺口 |
| tests/native_stop.test.cjs、test_native_interactive.py | 入口回归 | 双路线授权、重开和离线反例 |

## Decision And Alternatives

沿用主运行的同页监测、原生断言和交付登记。额外网页脚本、HTTP 补证和额外点击都无需引入。

## Detailed Change

只接受受信适配器在本步发现的必要缺项，用固定滚动恢复可见性，重新核范围后交原执行器取证。原生读值和定位分开记录。

## Impact Analysis

未配置时沿用原入口。允许 P1 补探的业务决定仍须由现有入口核实，项目外与失效授权均不放行。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 双路线 | node --test skills/ui-test/tests/native_stop.test.cjs | 初次失败与修复结果单列 | checks/T55/red.log、first.log、node.log |
| 原稿与回放 | pytest skills/ui-test/tests/test_native_interactive.py | 额外查询反例复现，定向 26 项通过，停止后禁取图的登记缺口单列修复 | checks/T55/query-red.log、green.log、register.log、register2.log、register3.log |
| 技能 | validate_create_skill.py --require-change-records | 本地候选 | checks/T55/skill.log |

## Safety And Privacy

本票仅运行离线替身，敏感项扫描见 checks/T55/scan.json。未调用外部模型和真实系统，不含客户原件。

## Risks And Follow-up

验证范围限已绑定的原生同页目标。真实双路、现场授权与独立上下文验收由主任务安排。无全局安装、宿主强制执行或发布结论。

Refs: #117, #195
