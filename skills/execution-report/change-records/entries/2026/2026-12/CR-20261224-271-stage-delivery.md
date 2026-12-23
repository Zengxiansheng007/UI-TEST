# CR-20261224-271 - 探索首发核对原计划，导出保留有效业务意见

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3，#167 T49 |
| Baseline | 909f9d374c5789bca34197d89f08ac123df7d7dc |
| Author | Codex |
| Related Records | #164、#166 |

## Summary

探索首发核对原计划，导出保留有效业务意见。

## Context And Problem

Midscene 交互计划缺少首发绑定，单文件遇到原缺图会丢失有效意见。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | #167 | 探索首发核对原计划，导出保留有效业务意见 |
| scripts/observations.py | #167 | 探索首发核对原计划，导出保留有效业务意见 |
| scripts/portable_report.py | #167 | 探索首发核对原计划，导出保留有效业务意见 |
| scripts/portable_review.py | #167 | 探索首发核对原计划，导出保留有效业务意见 |
| tests/test_portable_report.py | #167 | 探索首发核对原计划，导出保留有效业务意见 |
| tests/test_report_lifecycle.py | #167 | 探索首发核对原计划，导出保留有效业务意见 |

## Decision And Alternatives

沿用原有观察记录、计划快照和版本核对逻辑。仅依赖已登记的原件，目录和副本不能授予执行权限。

## Detailed Change

交付两路探索时，按当批计划摘要和每次尝试身份核对原计划。已有登记明确缺绑定时保留缺口，禁止按当前版本回填。导出仅沿用同版、无未决分歧的有效业务复判。执行时未取图、归档原图遗失、导出时丢图和内容不符分别标明。业务意见仅针对日常版原材料，导出件需独立核图及布局。

## Impact Analysis

两路交付共享计划核对。旧记录保留可核范围，首发、刷新、重发、导出与归档不派发新的业务动作。正式结果仍取当次 V5。

## Validation Evidence

受控离线任务为“按运行号查回两个用例及各自的尝试，再从副本核对当时原判和原图”。证据目录为 checks/167/implementation。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原缺口 | pytest 受控反例 | 首发、意见沿用、归档计划与遗失图分类均已复现 | red-mid.txt、red-copy.txt、red-retention.txt、red-loss.txt |
| 行为 | pytest 对应入口 | 按文件核具体执行项和断言 | green-copy.txt、green-loss.txt |
| 包与记录 | validate_create_skill.py 常规及 --require-change-records | 以候选日志为准 | execution-report-base.txt、execution-report-strict.txt |

## Safety And Privacy

只使用隔离合成材料。新增行敏感信息检查见 scan.json。无实际业务写入、外部模型调用、发布和全局安装。

## Risks And Follow-up

受控记录不能证明真实浏览器显示或真实独立代理结论。离线实看和现场材料比对按整票验收另记。

Refs: #117, #167
