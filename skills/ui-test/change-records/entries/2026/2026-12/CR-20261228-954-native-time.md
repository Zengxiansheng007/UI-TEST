# CR-20261228-954 - 按本次动作和观察窗核对原生断言

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff, safety-and-governance |
| Source | #117 v1.4 #194 T54 AC4、W030、W036 |
| Baseline | e0d4be76374a7d70401780a4876b0c4691c75ff4 |
| Author | Codex |
| Related Records | CR-20261228-854 |

## Summary

复开时按原稿逐项识别时间错配，排除旧任务，保留其余可核实值和原始回执。

## Context And Problem

合成反例中首项断言在步骤开始前已结束，引用、摘要和断言本身均自洽。原校验只比较断言自身的起止，报告和登记仍判通过。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/native_results.py | 原生事实复读 | 核对任务原件、调用时点及当前动作 |
| scripts/ui_test_core/case_results.py | 分项验收 | 保留原稿 v1.3 可交付的时间归属缺口 |
| tests/test_native_timing.py | 逐项回归 | 结构化断言、查询加断言、同页快照与原始调用 |
| references/interactive-exploration.md | 原生断言的时间归属 | 记录两路不同的时点来源和缺证处理 |

## Decision And Alternatives

沿用单项资格复核。Chrome v2 多项可共用一次同页快照，按原调用和对应源行核实，不给每个字段增加 SDK 时间。即时回执保持原有帧和反馈检查。

## Detailed Change

核对步骤、信号、实际动作、可见性恢复与该项检查时间。Midscene 核对当前任务与原件，排除写前读值。Chrome 核对本次运行、页面、回执、快照、源行与摘要。纯读时允许共用引用。时间归属不足时原始断言留存，报告和历史按现有逐项资格判为缺证，其他已证失败继续生效。

## Impact Analysis

旧记录按已有字段复读，不回写历史。无依据的工具名不能证明原生实值。未变更执行次数、现场权限、业务数据或旧报告。

## Validation Evidence

本机离线证据位于 checks/194-r2。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 反例 | 既有替身及逐项 pytest | 两路旧断言原均误判通过，新增用例修复前复现 | red.log、pytest-red.log、pytest-host-red.log、pytest-boundary-red.log |
| 报告和登记 | check.py，合成回执走 workflow 及登记回查 | 两路各 6 组，旧证缺项、已证不符、原件改动分别核对 | delivery.log、delivery/、final-lookup.json |
| 原件兼容 | copy_check.py，隔离副本和只读目录查询 | 8 个历史段共 58 项，逐项移动观察窗后拒绝，原件摘要保持 | final-copies.log、final-copies/copies.json |
| 回归 | pytest -p no:cacheprovider | 扩大检查 634 项通过、2 个简写替身交付失败，修正后定向复测含原失败项共 129 项通过，追加删除时钟反例后 131 项通过 | suite1.log、regression.log、omit-red.log、regression2.log |
| 候选包 | validate_create_skill.py --require-change-records | 候选 P0、P1、P2 均为 0 | skill-frozen.log |

## Safety And Privacy

不读取凭据，不启动浏览器、模型或业务写入。提交仅包含合成测试及通用代码和文档。变更增量敏感字段扫描见 scan.json。

## Risks And Follow-up

仅离线复核，并未新跑真实工具。归档时须保留相应 MCP 调用原件及其受信源行。缺证时保留原结论并标出分项缺口，未经全局安装、发布或宿主验收。

Refs: #117, #194
