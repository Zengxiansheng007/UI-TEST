# CR-20261227-746 - 同次写入分别核实即时提示与实时结果

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3 第 1、4、5、8 节，#140 运管端一次写入的时点核对 |
| Baseline | 7110e7bc62faab9f399dc19a6475d1f27b49e879 |
| Author | Codex |
| Related Records | CR-20261227-745 |

## Summary

主入口按原稿顺序分别交接本次提示和实时值。原生任务按判据独立核时、核动作和回放，缺即时帧时保留实时观察及必要只读查回。

## Context And Problem

同一写入的短时提示可能在整页取图结束前消失。后续实时标题与写入回执无法证明提示内容。原先单项限制无法在同一步完整核实两者。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs、interactive_native.cjs、interactive_monitor.cjs、durable_readback.cjs | 原生采样 | 主入口按原稿顺序分别交接本次提示和实时值。原生任务按判据独立核时、核动作和回放，缺即时帧时保留实时观察及必要只读查回。 |
| scripts/ui_test_core | 计划和重放 | 核对任务分组、动作时钟和原始读值，稳定标题不能补即时结果。 |
| tests | 双时点回归 | 检查许可、缺帧、身份、时序及原件替换等分支。 |
| references/interactive-exploration.md | 同帧说明 | 列出即时项和可选的第二个实时判据。 |

## Decision And Alternatives

沿用现有原生查询、断言和释放接口。按原稿逐项绑定，保留每个任务的原始时刻和独立请求，不新增写入或补拍历史画面。

## Detailed Change

主入口保留单项回执，也可按序核实即时业务项和实时业务项。冻结仅覆盖首项。失效的帧先释放，稳定结果重新读取。撤销、对象改变、换文档或无法安全继续时终止依赖。原稿要求的提示缺失时保留缺口。

## Impact Analysis

仅针对 Midscene 交互式写入。Chrome、单项删除、正式 V5 和历史原件保持原规则。写入效果仍要独立核实。新计划的实际模型调用与授权另核。

## Validation Evidence

离线日志位于 checks/140/receipt-W06。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 改前 | 原计划及执行器、回放反例 | 双项计划与完整任务组被拒绝 | py-red.log、node-red.log、trace-red.log |
| 执行与查回 | Node 串行合成检查 | 294 项通过 | node-g2.log |
| 原件重放 | Python 定向检查 | 422 项通过，末轮另验 | replay-g1.log |
| 取证和时钟 | Python 旧格式定向检查 | 旧格式检查见日志，最终汇总另列 | image-g2.log |

## Safety And Privacy

仅使用本地合成内容。未调用外部模型、浏览器或业务系统。新增行凭据和私有链接扫描见 scan.json。

## Risks And Follow-up

本次验证未覆盖实际冻结耗时、模型出口或真实业务。不得重办已派发写入。整票和宿主接纳另行验收。

Refs: #117, #140
