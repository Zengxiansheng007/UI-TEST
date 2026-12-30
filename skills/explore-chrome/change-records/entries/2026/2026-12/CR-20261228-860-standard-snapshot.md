# CR-20261228-860 - 将标准计划的快照绑定到本次调用

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff, safety-and-governance |
| Source | #199 AC1、AC2，#194 W036 |
| Baseline | f506dd48c46eb8c5469c106e12a5a9077bc821f2 |
| Author | Codex |
| Related Records | CR-20261228-954 |

## Summary

将标准计划的快照绑定到本次调用。

## Context And Problem

交互式观察通过分立回执定位。标准读取与快照共用编号，封存记录缺官方原行指针。受控测试从标准入口重现两种操作都丢失证据的问题。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/semantic.cjs、tests/test_semantic.py | 标准语义快照 | 标准观察按本次计划、动作、时点和原行摘要复核。只读可共用，点击后仍核独立快照。 |
| references/p0-runtime.md | 取证 | 区分标准读取和交互式观察 |

## Decision And Alternatives

只认当前调用提供的原行指针，不从项目中搜索同名文件。标准读取一次，其他操作后另取快照。

## Detailed Change

封存计划摘要、步骤、选择、动作、调用起止和源行定位。检查本页及原文摘要。错配仅使相应项不能证明业务符合。

## Impact Analysis

标准发布、历史查询及纯引用使用同一项核验。原交互路径仍要求回执原件，不补认旧快照，不影响执行权限。

## Validation Evidence

本机隔离证据在 checks/T59/fix，旧数据只读，完整结果和实际工具验证另在 #199 验收记录。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 红灯 | pytest test_semantic.py -k standard_snapshot | 两项缺证 | red1.txt |
| 复测 | pytest test_semantic.py test_native_timing.py | 初轮含临时路径及换行处理错误，短路径复验单列 | green1.txt、green2.txt |
| 运行验证 | runtime-verify | 合成调用，分别核原件和篡改后结果 | runtime1 |
| 包检查 | validate_create_skill.py --require-change-records | 本机候选，见分包输出 | explore-chrome-validation.log |

## Safety And Privacy

仅保存原行相对路径、行号、摘要及本次调用的公开标识和时间，沿用证据边界。增量敏感字段扫描见 scan.json。

## Risks And Follow-up

旧标准回执没有绑定原行时保留未判定，不重建不可证明的调用。未改变全局安装、外部权限或正式执行。

Refs: #199, #194
