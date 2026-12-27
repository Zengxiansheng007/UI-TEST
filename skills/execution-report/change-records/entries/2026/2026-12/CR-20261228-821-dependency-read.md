# CR-20261228-821 - 验证依赖中断时的业务判定和负向尝试缺口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3 / #140、#171 运管端 W17 复核 |
| Baseline | f049774cff34cc33e600624af5b205f1f931ee58 |
| Author | Codex |
| Related Records | CR-20261228-817、CR-20261228-818、CR-20261228-819 |

## Summary

验证依赖中断时的业务判定和负向尝试缺口。

## Context And Problem

此前交付回归缺少依赖中断，读不到可靠不符，且把负向未尝试降为一般缺口。

## Sections Changed

| File | Section | Change |
|---|---|---|
| tests/test_interactive_assessment.py | 定向验证 | 验证依赖中断时的业务判定和负向尝试缺口 |

## Decision And Alternatives

沿用已封存的交互、原生观察和四项判定。保持原件与摘要校验，避免仅凭停点补认，也不把未执行的负向操作当成已尝试。

## Detailed Change

在两条路线上检验首发报告、原件重开与只读登记。覆盖单项不符、另项缺失、只有缺失、停止位置与原件反例。保留真实执行者和负向缺口。

## Impact Analysis

继续按中断处理，保留不符和缺口。缺少可核实不符时，必要事实缺失仍为未判定。Chrome 不消费 Midscene 的 read_hint，不创建伪摘要。无提示旧包继续按原判据核对。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 故障复现 | 合成原件与组件入口 | 修改前失败 | receipt-W18 内的 red1d.log，red1b.log |
| 定向回归 | pytest、node --test --test-concurrency=1、离线原件 | 详见对应记录 | receipt-W18 内的 reports.log，green1b.log，run-check/result.json |
| 包与记录 | validate_create_skill.py --require-change-records | 仅候选 | receipt-W18/execution-report.log |

## Safety And Privacy

仅使用本地合成数据。新增行扫描见 receipt-W18/scan.log。无真实站点操作、模型调用或设备接入。

## Risks And Follow-up

尚需独立评审与现场核验。本次不含全量 CI、宿主晋升或部署。

Refs: #140、#171、N01、N06。
