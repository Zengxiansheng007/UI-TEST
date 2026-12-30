# CR-20261229-201 - 任务接续的逐段来源

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.4，#171、#198 集成复审 |
| Baseline | 9237bc18e996b614b1a004b5f528399610f96511 |
| Author | Codex |
| Related Records | CR-20261229-202 |

## Summary

按直接前段恢复尝试和停点，历史创建只计已用写入，原封存可验证，查询不重派。

## Context And Problem

第三段的创建依据与直接前段不同。此前只读创建依据，缺少任务绑定时又丢失已用写入。前段在效反证只更新原报告。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/task_progress.py | 接续 | 原段校验、旧封存兼容及只读查询 |
| scripts/ui_test_core/interactive_flow.py | 接续 | 重开时只读复核 |
| tests/test_chrome_continuation.py | 接续 | 三段、旧创建、登记与防重反例 |
| tests/test_task_report.py | 接续 | 前段改判联动 |

## Decision And Alternatives

沿用既有原件、登记、摘要和复核日志，拒绝用当前版本补写原件。无候选身份不计同版覆盖。

## Detailed Change

按直接前段恢复尝试和停点，历史创建只计已用写入，原封存可验证，查询不重派。 不把各次尝试拼成单次执行。暂缓、额外缺陷、重开各按有效答复处理。

## Impact Analysis

新封存保留来源，旧版只读核对。涉及执行报告、登记和查询。动作许可及防重规则不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | test_chrome_continuation.py | 两种丢段均已复现 | Ttrace/red.log |
| 回归 | pytest 定向离线对照 | 见本次独立执行日志 | Ttrace/chain1.log、Ttrace/review.log |
| 包检查 | validate_create_skill.py --require-change-records | 见独立日志 | Ttrace/ui-test.log |

## Safety And Privacy

仅使用离线合成材料。检查新增行的敏感信息，不含客户数据、凭据和真实对象。

## Risks And Follow-up

不代表真实业务验收或全局安装。缺原件或权限时不能增加覆盖。
