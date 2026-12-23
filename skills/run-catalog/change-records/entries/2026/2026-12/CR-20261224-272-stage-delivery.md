# CR-20261224-272 - 两路按调用顺序查回实际计划

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | run-catalog |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3，#167 T49 |
| Baseline | 909f9d374c5789bca34197d89f08ac123df7d7dc |
| Author | Codex |
| Related Records | #164、#166 |

## Summary

两路按调用顺序查回实际计划。

## Context And Problem

按用例名排序导致查询丢失跨用例的尝试次序，Midscene 交互计划未进入索引。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | #167 | 两路按调用顺序查回实际计划 |
| scripts/__init__.py | #167 | 两路按调用顺序查回实际计划 |
| scripts/lookup.py | #167 | 两路按调用顺序查回实际计划 |
| scripts/run_catalog.py | #167 | 两路按调用顺序查回实际计划 |
| tests/test_first_delivery.py | #167 | 两路按调用顺序查回实际计划 |

## Decision And Alternatives

沿用原有观察记录、计划快照和版本核对逻辑。仅依赖已登记的原件，目录和副本不能授予执行权限。

## Detailed Change

两路交互计划按运行号、路线、计划原字节摘要、用例、分支和尝试核对。按原观察记录顺序查回 attempts，用 source_pointer 定位原尝试，按用例或尝试筛选不改变身份。已有登记明确缺绑定时仍列缺口，旧 Chrome 仅在原登记无绑定字段且有可核实的原计划和观察摘要时显示对应历史版本。

## Impact Analysis

两路交付共享计划核对。旧记录保留可核范围，首发、刷新、重发、导出与归档不派发新的业务动作。正式结果仍取当次 V5。

## Validation Evidence

受控离线任务为“按运行号查回两个用例及各自的尝试，再从副本核对当时原判和原图”。证据目录为 checks/167/implementation。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原缺口 | pytest 受控反例 | 首发、意见沿用、归档计划与遗失图分类均已复现 | red-mid.txt、red-copy.txt、red-retention.txt、red-loss.txt |
| 行为 | pytest 对应入口 | 按文件核具体执行项和断言 | green-plan.txt、green-plan-r2.txt（未执行项排序回归）、green-order.txt（纠正） |
| 包与记录 | validate_create_skill.py 常规及 --require-change-records | 以候选日志为准 | run-catalog-base.txt、run-catalog-strict.txt |

## Safety And Privacy

只使用隔离合成材料。新增行敏感信息检查见 scan.json。无实际业务写入、外部模型调用、发布和全局安装。

## Risks And Follow-up

受控记录不能证明真实浏览器显示或真实独立代理结论。离线实看和现场材料比对按整票验收另记。

Refs: #117, #167
