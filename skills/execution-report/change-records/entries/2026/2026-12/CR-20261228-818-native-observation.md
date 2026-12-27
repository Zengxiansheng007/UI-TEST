# CR-20261228-818 - 保留负向尝试缺口和独立观察

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3 / #140 运管端 W16 双轴复核及 #171 合成对照 |
| Baseline | c4a754ab1a8d224872c13a1e599d627cf572ba31 |
| Author | Codex |
| Related Records | CR-20261227-757、CR-20261227-758、CR-20261228-816 |

## Summary

保留负向尝试缺口和独立观察。

## Context And Problem

漏做负向尝试会把独立原生不符改作未判定。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/four_results.py | 运管端原生观察 | 分列动作是否完整、实际派发与独立观察。可靠不符优先，符合也不补过必要操作。 |
| tests/test_interactive_assessment.py | 运管端原生观察 | 补充对应对照或使用边界 |

## Decision And Alternatives

复用原生采集和封存读取链。保留原稿、执行计划、交互子动作和独立读值。不补写历史或推断工具没有做过的操作。

## Detailed Change

分列动作是否完整、实际派发与独立观察。可靠不符优先，符合也不补过必要操作。

## Impact Analysis

旧无读法字段保持兼容。已指定读法的观察缺少对应摘要时须列缺口。状态观察不解锁写入，不代表已尝试禁用操作。不得重放已派发动作。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 故障复现 | Python 原稿、投影与报告，Node 原生组件 | 修复前失败 | receipt-W17/red1.log 至 red4.log |
| 运管端组件 | pytest、node --test --test-concurrency=1 | 见候选独立运行凭据 | receipt-W17/result.md |
| 包与记录 | validate_create_skill.py --require-change-records | 见对应包校验日志 | receipt-W17/execution-report-records.log |

## Safety And Privacy

仅使用本地合成原件。新增内容扫描结果保存在 receipt-W17/scan.log。没有实际认证、模型请求或业务操作。

## Risks And Follow-up

未运行现场、完整 CI 或宿主晋升。另由独立评审和现场运行复核。合成证据不能代替真实执行者证明。

Refs: #140、#171、N01、N06、N34。
