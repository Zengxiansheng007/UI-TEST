# CR-20261229-312 - 按完整报告核验登记重试

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance |
| Source | #117 v1.4 第 259、302、306 行，#199 局部恢复复核 |
| Baseline | 3c04757f5e6415c6000e63a49a35f631efb5516e |
| Author | Codex |
| Related Records | CR-20261229-311 |

## Summary

在写入摘要和索引前，对照含复核面板的最终页面。

## Context And Problem

原 HTML 已写出但尚无 stage.json 时，旧逻辑用未加复核面板的中间页面与已发布正文比较，误报 E_STAGE_REPORT_COLLISION。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/stage_report.py | publish_stage_report | 在复核面板渲染后、落盘前按最终字节检查冲突 |
| ../ui-test/tests/test_task_progress.py | 登记中断 | 验证相同页面补登和冲突保护 |

## Decision And Alternatives

minimal-change。保留原有模块冲突拒绝规则，精确比较最终页面字节。

## Detailed Change

组装索引、摘要和完整页面后再决定是否存在冲突。尚无登记记录且报告已存在时，只复用逐字节一致的原页面。

## Impact Analysis

已登记或新交付仍沿用原渲染和保护机制。与原件不一致的页面仍须另行核实。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | 封存重试 | 复现 E_STAGE_REPORT_COLLISION | Seal3c/test-green.log |
| 局部回归 | pytest 交互登记恢复与模块共享报告 | 2 + 7 通过 | Seal3c/test-retry.log、Seal3c/shared.log |
| 包校验 | validate_create_skill.py 普通及 --require-change-records | 结果见原始记录 | Seal3c/report-base.log、Seal3c/report-records.log |

## Safety And Privacy

仅隔离本地合成材料，无客户数据、模型调用、现场派发或全局安装。新增内容敏感信息检查见 Seal3c/scan.log。

## Risks And Follow-up

仅覆盖封存交付恢复。整套集成、现场和发布由上级任务分别核对。
