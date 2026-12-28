# CR-20261229-204 - 分列原编辑和后续查明结果

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.4，#171、#198 集成复审 |
| Baseline | 6356a7cbb701c18d725359db66fb8da43320cd35 |
| Author | Codex |
| Related Records | CR-20261229-203 |

## Summary

累计编辑按原次计数，展示查回段、步骤、候选、时间与查回凭据。

## Context And Problem

前段已派发编辑，后段核实原对象结果。只按前段未知值汇总会遗漏查明的效果，覆盖原件又会丢失当时的判断。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/task_view.py | 接续 | 原次与补查并列 |

## Decision And Alternatives

沿用既有原件、登记、摘要和复核日志，拒绝用当前版本补写原件。无候选身份不计同版覆盖。

## Detailed Change

累计编辑按原次计数，展示查回段、步骤、候选、时间与查回凭据。 不把各次尝试拼成单次执行。不以查明结果补充原首返证据或重置已用次数。

## Impact Analysis

新封存保留来源，旧版只读核对。涉及执行报告、登记和查询。动作许可及防重规则不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | test_task_readback.py | 两路仍显示未知均已复现 | Ttrace/editred.log |
| 回归 | pytest 定向离线对照 | 见本次独立执行日志 | Ttrace/edit.log |
| 包检查 | validate_create_skill.py --require-change-records | 见独立日志 | Ttrace/execution-report-edit.log |

## Safety And Privacy

仅使用离线合成材料。检查新增行的敏感信息，不含客户数据、凭据和真实对象。

## Risks And Follow-up

不代表真实业务验收或全局安装。缺原件或权限时不能增加覆盖。
