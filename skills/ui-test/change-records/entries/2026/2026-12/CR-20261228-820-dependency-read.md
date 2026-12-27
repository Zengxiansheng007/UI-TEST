# CR-20261228-820 - 校验依赖停点并在派发前检查 Chrome 读法

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff, references-and-assets |
| Source | #117 v1.3 / #140、#171 运管端 W17 复核 |
| Baseline | f049774cff34cc33e600624af5b205f1f931ee58 |
| Author | Codex |
| Related Records | CR-20261228-817、CR-20261228-818、CR-20261228-819 |

## Summary

校验依赖停点并在派发前检查 Chrome 读法。

## Context And Problem

未区分完成原生读值后的依赖中断和动作截断。预检允许 Chrome 收到只适用于 Midscene 的读法。

## Sections Changed

| File | Section | Change |
|---|---|---|
| references/interactive-exploration.md | 适用范围 | 校验依赖停点并在派发前检查 Chrome 读法 |
| scripts/chrome_batch.cjs | 执行与复核 | 校验依赖停点并在派发前检查 Chrome 读法 |
| scripts/interactive.cjs | 执行与复核 | 校验依赖停点并在派发前检查 Chrome 读法 |
| scripts/ui_test_core/case_results.py | 执行与复核 | 校验依赖停点并在派发前检查 Chrome 读法 |
| scripts/ui_test_core/interactive_native.py | 执行与复核 | 校验依赖停点并在派发前检查 Chrome 读法 |
| scripts/ui_test_core/interactive_projection.py | 执行与复核 | 校验依赖停点并在派发前检查 Chrome 读法 |
| tests/chrome_batch.test.cjs | 定向验证 | 校验依赖停点并在派发前检查 Chrome 读法 |
| tests/native_stop.test.cjs | 定向验证 | 校验依赖停点并在派发前检查 Chrome 读法 |
| scripts/observer/chrome_checks.cjs | 执行与复核 | 校验依赖停点并在派发前检查 Chrome 读法 |

## Decision And Alternatives

沿用已封存的交互、原生观察和四项判定。保持原件与摘要校验，避免仅凭停点补认，也不把未执行的负向操作当成已尝试。

## Detailed Change

首发按批准动作总数、实际处置和未通过的依赖项核对停点。重开核原始检查、时序、末步和观察者。仅复用可核实的事实。交互和批量入口提前检查整份 Chrome 原稿与计划。

## Impact Analysis

继续按中断处理，保留不符和缺口。缺少可核实不符时，必要事实缺失仍为未判定。Chrome 不消费 Midscene 的 read_hint，不创建伪摘要。无提示旧包继续按原判据核对。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 故障复现 | 合成原件与组件入口 | 修改前失败 | receipt-W18 内的 red.log，red1b.log，red2-extra.log |
| 定向回归 | pytest、node --test --test-concurrency=1、离线原件 | 详见对应记录 | receipt-W18 内的 targeted.log，green-matrix.log，node-final.log |
| 包与记录 | validate_create_skill.py --require-change-records | 仅候选 | receipt-W18/ui-test.log |

## Safety And Privacy

仅使用本地合成数据。新增行扫描见 receipt-W18/scan.log。无真实站点操作、模型调用或设备接入。

## Risks And Follow-up

尚需独立评审与现场核验。本次不含全量 CI、宿主晋升或部署。

Refs: #140、#171、N01、N06。
