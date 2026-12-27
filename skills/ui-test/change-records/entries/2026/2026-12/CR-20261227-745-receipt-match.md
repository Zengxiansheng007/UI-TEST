# CR-20261227-745 - 同批即时提示按可归属的新信号取样

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance |
| Source | #117 集成规格复审，#140 同屏提示反例 |
| Baseline | 9980e6610f2f5f4414f3025f4fc1246304ab21f2 |
| Author | Codex |
| Related Records | CR-20261227-744 |

## Summary

在同一批可用事件内，以唯一匹配的可见提示触发一次即时采样。保留其他提示各自的原文、归属和时点。

## Context And Problem

无关错误组件优先于匹配文案的通用提示，导致首次采样前把唯一匹配提示视为冲突。两个到达顺序都能复现。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs | waitReceipt | 同批先选符合动作归属的匹配信号。 |
| tests/interactive.test.cjs、tests/readback_guard.test.cjs | 即时采样与删除查回 | 覆盖双向顺序、额外错误、禁错、重复匹配和已归属的回滚。 |
| references/interactive-exploration.md | Midscene 瞬时提示 | 分列选择、原生断言及其他事件。 |

## Decision And Alternatives

沿用原有监测器、比较器和采样前后检查。按组件类型固定排序无法处理任意顺序的同批新信号。保留无匹配时的原始回执采样，允许原生观察真实的失败结果。

## Detailed Change

采样信号仅从当前动作或无显式归属的候选中选择。监测继续记录全部事件，原生断言仍读实际画面。保留旧同文、多个可见匹配、错动作、换页、超时和节点替换检查。

## Impact Analysis

限 P0 和获准 P1 新补探共用的 Midscene 即时采样。纯引用、普通监测、Chrome、正式 V5 及已封存原件不变。

## Validation Evidence

离线记录在 checks/140/receipt-W05。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 同批事件 | Node 内存替身 | 改前双向均失败，改后定向 5 项通过 | red.log、green.log |
| 查回与监测 | Node 串行 4 个测试文件 | 255 项通过，额外错误保留，已归属回滚阻止确认 | node.log |
| 原生及删除回放 | pytest 两个测试文件 | 首次模块路径缺失，设置本次进程 PYTHONPATH 后 319 项通过 | replay.log、replay-fixed.log |
| Skill 结构与记录 | validate_create_skill.py --require-change-records | 本地候选通过，无 P0、P1、P2 | skill-pre.log |

## Safety And Privacy

新增行敏感信息扫描未发现凭据或私有链接（scan.json）。使用本地合成文案，不新增授权或外部传输。原生证据、一次确认和同路线完整查回仍须独立核对。

## Risks And Follow-up

仅验证离线条件。业务现场和实际模型结果另验。写入结果未知不得重提。

Refs: #117, #140
