# CR-20261228-819 - 保留原生观察读法摘要

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff, references-and-assets |
| Source | #117 v1.3 / #140 运管端 W16 双轴复核及 #171 合成对照 |
| Baseline | c4a754ab1a8d224872c13a1e599d627cf572ba31 |
| Author | Codex |
| Related Records | CR-20261227-757、CR-20261227-758、CR-20261228-816 |

## Summary

保留原生观察读法摘要。

## Context And Problem

查询和断言虽共用读法，复开时缺少可核对的实际依据。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/exploration-delivery.md | 运管端原生观察 | 补充对应对照或使用边界 |
| scripts/native_results.cjs | 运管端原生观察 | 同一项只取一次原始读法，查询和断言共用，原生事实保留该段 UTF-8 字节摘要。 |
| tests/interactive.test.cjs | 运管端原生观察 | 补充对应对照或使用边界 |
| tests/native_results.test.cjs | 运管端原生观察 | 补充对应对照或使用边界 |

## Decision And Alternatives

复用原生采集和封存读取链。保留原稿、执行计划、交互子动作和独立读值。不补写历史或推断工具没有做过的操作。

## Detailed Change

同一项只取一次原始读法，查询和断言共用，原生事实保留该段 UTF-8 字节摘要。

## Impact Analysis

旧无读法字段保持兼容。已指定读法的观察缺少对应摘要时须列缺口。状态观察不解锁写入，不代表已尝试禁用操作。不得重放已派发动作。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 故障复现 | Python 原稿、投影与报告，Node 原生组件 | 修复前失败 | receipt-W17/red1.log 至 red4.log |
| 运管端组件 | pytest、node --test --test-concurrency=1 | 见候选独立运行凭据 | receipt-W17/result.md |
| 包与记录 | validate_create_skill.py --require-change-records | 见对应包校验日志 | receipt-W17/explore-records.log |

## Safety And Privacy

仅使用本地合成原件。新增内容扫描结果保存在 receipt-W17/scan.log。没有实际认证、模型请求或业务操作。

## Risks And Follow-up

未运行现场、完整 CI 或宿主晋升。另由独立评审和现场运行复核。合成证据不能代替真实执行者证明。

Refs: #140、#171、N01、N06、N34。
