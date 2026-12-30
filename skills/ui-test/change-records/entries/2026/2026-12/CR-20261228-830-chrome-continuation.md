# CR-20261228-830 - 核实已封存的 Chrome 创建后仅接续原对象剩余编辑和删除

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff, references-and-assets |
| Source | #117 v1.3、#171 运管补验 W23 |
| Baseline | 2f6b17f94badd9a9c7e127a7e7000e9c570fed03 |
| Author | Codex |
| Related Records | CR-20261228-829 |

## Summary

核实已封存的 Chrome 创建后仅接续原对象剩余编辑和删除。

## Context And Problem

原创建已由独立只读步骤核实，后续因只读步骤中断。Chrome 新运行仍要求先在本次创建。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/chrome_continuation.py | verify、runtime、seed、replay | 核实创建证据和只读查回，在新段中核对对象与履历 |
| scripts/ui_test_core/workflow.py、interactive_flow.py | 交互入口 | 串行预约前验证，独立占用一次接续 |
| scripts/chrome_continuation.cjs、effect_guard.cjs、interactive.cjs、durable_readback.cjs | 执行 | 复核原件及同页列表、表单、写入与查回 |
| scripts/ui_test_core/interactive_publish.py、interactive_projection.py | 回放 | 核对当前段与原始状态，保留独立报告 |
| references/interactive-exploration.md | Chrome serial continuation | 约定请求引用及宿主提供的现场读法 |
| tests/test_chrome_continuation.py、chrome_continuation.cjs、interactive_non_dispatch.cjs、仓库 tests/isolated.json | 合成回归 | 原件、缺证、变更、换号、现场定位、批准与防重 |

## Decision And Alternatives

旧申请仅用于证明已经发生的事实。新申请须重新核对并批准。复用原封存回放和效果预约，不增加创建次数，不将中断视为未写入。

## Detailed Change

新申请只引用旧运行和原件摘要。由项目回放原交付，并绑定新一轮的现场身份、写入和封存。限定一次创建后编辑和删除同一对象。登录及只读前置项可按原稿前缀恢复。对旧创建保留原始未知结果，以已封存的独立查回证明效果。

## Impact Analysis

仅限同项目串行 Chrome 测试。原件、Midscene 接续、旧计划和已有防重均保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 合成回归 | pytest test_chrome_continuation.py | 原因复现后验证 | receipt-W23/r1.log、g0.log、result.md |
| 现场原件 | 只读回放及内存中裁剪 | 原 35 步与新 20 步预检通过 | receipt-W23/old-proof.log |
| 关联检查 | Node、pytest 与技能验证 | 结果另列 | receipt-W23/result.md、ui-test.log |

## Safety And Privacy

业务原件不进入仓库。仅使用获准的本地只读证据和离线合成样本。增量扫描见 receipt-W23/scan.log。

## Risks And Follow-up

适用同一批次仅有一次创建且后续未写的场景。实际列表可见链接及表单地址格式须在现场满足约定。原件无法核实时停止，未进行业务操作、安装、发布或远端验收。
