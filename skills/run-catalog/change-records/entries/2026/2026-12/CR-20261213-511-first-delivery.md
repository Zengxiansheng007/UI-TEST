# CR-20261213-511 - 首次交付绑定原尝试版本

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | run-catalog |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, core-skill-md |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 · T11 / N11 |
| Baseline | 8b886a3 |
| Author | Codex |
| Related Records | CR-20261213-413 |

## Summary

首发和索引重放共用运行、用例、分支、尝试和计划摘要核对。错绑列缺项，已归档版本沿用封存记录。

## Context And Problem

目录推导的 Chrome 计划未持久化到首次交付，重建也可能接受其他批次的绑定。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/__init__.py、scripts/run_catalog.py、tests/test_first_delivery.py、SKILL.md | 交付与恢复 | 首发和索引重放共用运行、用例、分支、尝试和计划摘要核对。错绑列缺项，已归档版本沿用封存记录。 |

## Decision And Alternatives

沿用原项目的快照与尝试标识。按本次已选版本核对，保留旧件缺口，避免从当前目录反推。

## Detailed Change

首发和索引重放共用运行、用例、分支、尝试和计划摘要核对。错绑列缺项，已归档版本沿用封存记录。 未启动计划不增加尝试。底层 SQLite 暂不可写时保留阶段原件，恢复后从原记录更新同一运行。

## Impact Analysis

影响 Chrome 探索正文及计划查询。保持正式 V5、Midscene 的所选计划快照、模块更正和已归档记录的身份。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 受控回归 | pytest skills/run-catalog/tests/test_first_delivery.py | 见本地 T11 记录 | 隔离双例、目录丢失、错绑与重发 |
| 正式与归档 | pytest skills/ui-test/tests/test_formal_read_only.py skills/artifact-governance/tests/test_archive_review.py::test_isolated_restore_keeps_historical_verdict | 通过 | 本地合成 V5、独立副本恢复 |
| 包及增量 | validate_create_skill.py --require-change-records 和增量检查 | 见本地 T11 记录 | 静态候选检查 |

## Safety And Privacy

合成标识，离线执行。未传送客户数据，未授权主机安装或业务动作。敏感内容扫描随增量校验记录。

## Risks And Follow-up

仅验证本地候选。缺少原计划、原执行记录或可核实绑定时须继续列缺项。真实项目与独立审阅另行验收。

Refs: N11 · W011 · H07 · H10
