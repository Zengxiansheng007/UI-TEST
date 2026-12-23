# CR-20261224-273 - 隔离归档内核对两路探索原计划

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | artifact-governance |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3，#167 T49 |
| Baseline | 909f9d374c5789bca34197d89f08ac123df7d7dc |
| Author | Codex |
| Related Records | #164、#166 |

## Summary

隔离归档内核对两路探索原计划。

## Context And Problem

Midscene 封存计划遗失时缺少归因，归档尝试与当时计划没有逐项比对。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | #167 | 隔离归档内核对两路探索原计划 |
| scripts/archive_reader.py | #167 | 隔离归档内核对两路探索原计划 |
| scripts/archive_review.py | #167 | 隔离归档内核对两路探索原计划 |
| scripts/artifact_inventory.py | #167 | 隔离归档内核对两路探索原计划 |
| tests/test_archive_review.py | #167 | 隔离归档内核对两路探索原计划 |

## Decision And Alternatives

沿用原有观察记录、计划快照和版本核对逻辑。仅依赖已登记的原件，目录和副本不能授予执行权限。

## Detailed Change

归档前核对两路交互探索的已登记计划。缺少当时计划时保留工作副本并查明缺口。核对每次尝试的计划摘要、入口和身份，恢复只读已核实的归档原件。历史缺项不推断为已执行，不转移执行或写入权限。

## Impact Analysis

两路交付共享计划核对。旧记录保留可核范围，首发、刷新、重发、导出与归档不派发新的业务动作。正式结果仍取当次 V5。

## Validation Evidence

受控离线任务为“按运行号查回两个用例及各自的尝试，再从副本核对当时原判和原图”。证据目录为 checks/167/implementation。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原缺口 | pytest 受控反例 | 首发、意见沿用、归档计划与遗失图分类均已复现 | red-mid.txt、red-copy.txt、red-retention.txt、red-loss.txt |
| 行为 | pytest 对应入口 | 按文件核具体执行项和断言 | green-retention.txt、green-mid-restore.txt |
| 包与记录 | validate_create_skill.py 常规及 --require-change-records | 以候选日志为准 | artifact-governance-base.txt、artifact-governance-strict.txt |

## Safety And Privacy

只使用隔离合成材料。新增行敏感信息检查见 scan.json。无实际业务写入、外部模型调用、发布和全局安装。

## Risks And Follow-up

受控记录不能证明真实浏览器显示或真实独立代理结论。离线实看和现场材料比对按整票验收另记。

Refs: #117, #167
