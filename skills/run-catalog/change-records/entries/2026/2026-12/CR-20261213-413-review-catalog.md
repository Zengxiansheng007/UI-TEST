# CR-20261213-413 - 按项目、模块与待审状态查回本批

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | run-catalog |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UI-TEST #114 T13 |
| Baseline | f8cdb18 |
| Author | Codex |
| Related Records | CR-20261213-410、CR-20261213-411、CR-20261212-109 |

## Summary

在内存或项目 SQLite 中从原件与历次答复重建 stage_reviews。保留原尝试状态并返回有效统计与同步缺口。

## Context And Problem

项目查回原先只能按运行和尝试状态检索。答复晚于交付或索引不可写时，旧目录未能标明哪些结论需要同步。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、scripts/review_catalog.py、run_catalog.py、lookup.py、catalog_html.py、catalog_delivery.py、project_catalog.py 及 tests/test_review_catalog.py | 按项目、模块与待审状态查回本批 | 在内存或项目 SQLite 中从原件与历次答复重建 stage_reviews。保留原尝试状态并返回有效统计与同步缺口。 |

## Decision And Alternatives

保留原件和答复历史为查回依据。复用 T11 的裁决与 T10 的统计，SQL 仅保存可重建的查询数据。

## Detailed Change

在内存或项目 SQLite 中从原件与历次答复重建 stage_reviews。保留原尝试状态并返回有效统计与同步缺口。 运行、尝试与提交次数不变，报告路径沿用本批登记。

## Impact Analysis

关联 run-catalog、review、execution-report 和 explore-chrome。归档副本按原时点读取，不改变正式判定和业务写入授权。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 查回及恢复 | pytest skills/run-catalog/tests/test_review_catalog.py | 先红后绿，覆盖多批选择、故障及重发 | 本机 T13 red、green 日志 |
| 离线样本 | 核对 T10 重定位副本与合成近似批次 | 真实 SQLite，受控答复，未操作页面 | 本机 T13 验收目录 |
| 包检查 | validate_create_skill.py skills/run-catalog --require-change-records | 见本机验证结果 | T13 validate.log |

## Safety And Privacy

本地隔离资料，不保存业务正文或答复内容到登记索引。变更敏感数据检查见 T13 validate.log。未调用模型或外部服务。

## Risks And Follow-up

本地候选验证不代表宿主安装批准。新对话实查单列，真实跨阶段贯通由 T17 核对。

Refs: UI-TEST #114 T13, Q008, N11, N12, N14, N17.
