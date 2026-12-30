# CR-20261222-812 - 按运行号和尝试查回同版结论

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | run-catalog |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #158 T40 |
| Baseline | b051af3 |
| Author | Codex |

## Summary

按运行号和尝试查回同版结论

## Context And Problem

旧通过字段合并了执行、业务和额外异常。新版需从批准原稿独立核验结果，原件与旧判不动。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、assessments.py、lookup.py、catalog_html.py | 探索交付 | 按运行号和尝试查回同版结论 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

从本次原件及复核版本核对每项依据，项目目录按运行号展示原稿与实际读值。SQLite 只保留汇总状态，待审与缺图不改业务原判。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | pytest skills/execution-report/tests/test_four_results.py 及本包变更记录校验 | 13 项四项判定测试通过，目录、报告与异常复核回归共 16 项通过。三包候选校验 0 发现。目录回归曾因同名变量失败 3 项，修复后 4 项全过。 | 合成样本及受控回执，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #158
