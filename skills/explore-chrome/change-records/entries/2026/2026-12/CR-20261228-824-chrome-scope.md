# CR-20261228-824 - 按新计划的实际补探范围核对 Chrome 读法

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff, references-and-assets |
| Source | #117 v1.3 / #140、#171 运管端 W18 复核 |
| Baseline | 530a20449f056dac3f7c27c58e671537f4fab7cd |
| Author | Codex |
| Related Records | CR-20261228-820、CR-20261228-822 |

## Summary

按新计划的实际补探范围核对 Chrome 读法。

## Context And Problem

对整个初稿检查执行限制，阻断只读评审，也未覆盖由 chrome 字段生成的实际动作。

## Sections Changed

| File | Section | Change |
|---|---|---|
| scripts/p1_exploration.cjs | Chrome P1 和原生读法 | 按新计划的实际补探范围核对 Chrome 读法 |
| references/p1-runtime.md | Chrome P1 和原生读法 | 按新计划的实际补探范围核对 Chrome 读法 |
| tests/semantic.test.cjs | Chrome P1 和原生读法 | 按新计划的实际补探范围核对 Chrome 读法 |
| tests/p1_exploration.test.cjs | Chrome P1 和原生读法 | 按新计划的实际补探范围核对 Chrome 读法 |

## Decision And Alternatives

只按实际新计划判定执行兼容性。保留原始读法，禁止补造摘要或通过删去要求执行。

## Detailed Change

完整初稿仍逐项比对。只在形成新计划后、预留运行号前核对实际缺口、必要抵达及原稿。无派发路径保留交接与已核原件。

## Impact Analysis

只读评审保留已核实的 Midscene 原件与缺证限制。已有行动获准不表示可以重做。拒绝时不预留新运行号，继续沿用下游发布校验。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 故障复现 | 独立只读入口和 P1 初稿 | 修改前失败 | receipt-W19 的 red-guard.log、red-p1.log、red-cross.log |
| 回归 | node --test 和 pytest | 定向通过 | receipt-W19 的 green-guard.log、green-p1b.log 和 green-cross.log |
| 命令行 | runtime-verify | 2 项符合预期 | receipt-W19/run-check/result.json |
| 包与记录 | validate_create_skill.py --require-change-records | 仅候选 | receipt-W19/explore-chrome.log |

## Safety And Privacy

使用合成请求与本地原件。新增行扫描记录见 receipt-W19/scan.log。未启动浏览器或调用模型。

## Risks And Follow-up

本次限离线技术复核，未做完整 CI、实际 PR、宿主晋升或运管现场验证。仍须独立评审。

Refs: #117、#140、#171。
