# CR-20261228-822 - 在 Chrome 首次派发前拒绝无法核实的原生读法

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff, references-and-assets |
| Source | #117 v1.3 / #140、#171 运管端 W17 复核 |
| Baseline | f049774cff34cc33e600624af5b205f1f931ee58 |
| Author | Codex |
| Related Records | CR-20261228-817、CR-20261228-818、CR-20261228-819 |

## Summary

在 Chrome 首次派发前拒绝无法核实的原生读法。

## Context And Problem

Chrome 结构化观察和快照无法证明已应用 Midscene 读法，可能执行后才发现原件无法通过校验。

## Sections Changed

| File | Section | Change |
|---|---|---|
| references/p0-runtime.md | 适用范围 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| references/p1-runtime.md | 适用范围 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| scripts/chrome_step.cjs | 执行与复核 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| scripts/interactive.cjs | 执行与复核 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| scripts/p1_exploration.cjs | 执行与复核 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| scripts/publish.py | 执行与复核 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| scripts/semantic.cjs | 执行与复核 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| scripts/step_actions.cjs | 执行与复核 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| tests/interactive_actor.test.cjs | 定向验证 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| tests/p1_exploration.test.cjs | 定向验证 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| tests/semantic.test.cjs | 定向验证 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| tests/semantic_review.test.cjs | 定向验证 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |
| tests/test_semantic.py | 定向验证 | 在 Chrome 首次派发前拒绝无法核实的原生读法 |

## Decision And Alternatives

沿用已封存的交互、原生观察和四项判定。保持原件与摘要校验，避免仅凭停点补认，也不把未执行的负向操作当成已尝试。

## Detailed Change

常规计划、交互、单步、批量和 P1 入口复用读法预检。保留不含提示的结构化观察与快照。直接调用适配器时仍需调用方预审全计划。

## Impact Analysis

继续按中断处理，保留不符和缺口。缺少可核实不符时，必要事实缺失仍为未判定。Chrome 不消费 Midscene 的 read_hint，不创建伪摘要。无提示旧包继续按原判据核对。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 故障复现 | 合成原件与组件入口 | 修改前失败 | receipt-W18 内的 red-hint.log，red2.log，red2-node.log，red2-p1.log，red3.log |
| 定向回归 | pytest、node --test --test-concurrency=1、离线原件 | 详见对应记录 | receipt-W18 内的 green2.log，semantic.log，node-final.log |
| 包与记录 | validate_create_skill.py --require-change-records | 仅候选 | receipt-W18/explore-chrome.log |

## Safety And Privacy

仅使用本地合成数据。新增行扫描见 receipt-W18/scan.log。无真实站点操作、模型调用或设备接入。

## Risks And Follow-up

尚需独立评审与现场核验。本次不含全量 CI、宿主晋升或部署。

Refs: #140、#171、N01、N06。
