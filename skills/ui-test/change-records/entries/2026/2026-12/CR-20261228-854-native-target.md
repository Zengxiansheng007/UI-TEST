# CR-20261228-854 - 编辑入口与断言复开

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff, safety-and-governance |
| Source | #117 v1.4 W036、#194 |
| Baseline | 34d18643255faec49cc64d263bbf7f325d9587ec |
| Author | Codex |
| Related Records | CR-20261228-830 |

## Summary

W036 核实编辑行与原生断言的实际依据。

## Context And Problem

编辑接续仅检查固定的哈希参数，复开时未核对单次断言任务。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md | 编辑入口与断言复开 | 按已封存的对象、环境、账号和发布身份检查当前行与其编辑链接。到达后重验表单原值，写入前复核地址和账号。单次断言回放绑定任务和动作。 |
| scripts/chrome_continuation.cjs | 编辑入口与断言复开 | 按已封存的对象、环境、账号和发布身份检查当前行与其编辑链接。到达后重验表单原值，写入前复核地址和账号。单次断言回放绑定任务和动作。 |
| scripts/interactive.cjs | 编辑入口与断言复开 | 按已封存的对象、环境、账号和发布身份检查当前行与其编辑链接。到达后重验表单原值，写入前复核地址和账号。单次断言回放绑定任务和动作。 |
| scripts/ui_test_core/chrome_continuation.py | 编辑入口与断言复开 | 按已封存的对象、环境、账号和发布身份检查当前行与其编辑链接。到达后重验表单原值，写入前复核地址和账号。单次断言回放绑定任务和动作。 |
| scripts/ui_test_core/native_results.py | 编辑入口与断言复开 | 按已封存的对象、环境、账号和发布身份检查当前行与其编辑链接。到达后重验表单原值，写入前复核地址和账号。单次断言回放绑定任务和动作。 |
| tests/chrome_continuation.cjs | 编辑入口与断言复开 | 按已封存的对象、环境、账号和发布身份检查当前行与其编辑链接。到达后重验表单原值，写入前复核地址和账号。单次断言回放绑定任务和动作。 |
| tests/test_native_interactive.py | 编辑入口与断言复开 | 按已封存的对象、环境、账号和发布身份检查当前行与其编辑链接。到达后重验表单原值，写入前复核地址和账号。单次断言回放绑定任务和动作。 |

## Decision And Alternatives

沿用现有交互、权限及报告入口。地址或层级变化不能单独决定对象，布尔判断不能代替业务实值。

## Detailed Change

按已封存的对象、环境、账号和发布身份检查当前行与其编辑链接。到达后重验表单原值，写入前复核地址和账号。单次断言回放绑定任务和动作。

## Impact Analysis

按同一项目内的原始运行和计划核对，保留旧报告、动作预算和独立的失败记录。未增加模型权限。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 入口和定位 | node --test | 合成样本复现与回归 | T54/red-hierarchy.txt、routes-final.txt |
| 原生实值 | node --test | 单次 SDK 形状和必要反例 | T54/red-native.txt、red-negative.txt、routes-final.txt |
| 接续和复开 | pytest | 本地原件与隔离工作流 | T54/red-chrome.txt、green-chrome-2.txt、green-replay.txt |
| 技能结构 | validate_create_skill.py --require-change-records | 以候选原始输出为准 | T54/ui-test.txt |

## Safety And Privacy

仅用虚构业务字段，扫描增量见 T54/scan.txt。禁止保存模型自由文本、认证值或把别的执行者结果写成原生实值。

## Risks And Follow-up

本地结果限隔离样本。真实浏览器、真实模型、独立复核及整票验收由集成方另行核实，未发布、安装或外发。

Refs: #194
