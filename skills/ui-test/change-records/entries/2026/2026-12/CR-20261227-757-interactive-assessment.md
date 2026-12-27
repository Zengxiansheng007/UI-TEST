# CR-20261227-757 - 核对交互式业务操作与实际派发

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | #117 v1.3 / #140 |
| Baseline | 532a4eaaf958911a940bbd5714f0aeda0eb7e0a8 |
| Author | Codex |
| Related Records | CR-20261227-758 |

## Summary

核对交互式业务操作与实际派发。

## Context And Problem

封存记录的末个工具不能单独表明整步操作。纯认证准备与业务必验缺项未区分。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_projection.py | 交互式判定 | 核对交互式业务操作与实际派发 |
| scripts/ui_test_core/interactive_flow.py | 交互式判定 | 核对交互式业务操作与实际派发 |
| scripts/ui_test_core/case_results.py | 交互式判定 | 核对交互式业务操作与实际派发 |
| scripts/ui_test_core/interactive_native.py | 条件查询 | 原稿与执行计划须共同批准 |
| scripts/ui_test_core/interactive_publish.py | 条件查询 | 保留本轮获准的观察条件 |

## Decision And Alternatives

保留封存原件与实际工具，四项判定复核每个已派发子动作。避免放宽普通包的操作匹配，避免从工具返回推断业务结果。

## Detailed Change

按原稿、计划和落盘交互原件核对动作次序、派发、主体与工具。仅首步受控登录在有独立必验业务步骤时可显式声明空业务断言，保留登录检查。

当原稿和实际计划的同一步均显式指定 `observe_if_skipped=true`，且该查询的每个动作均为可选、非写入、已记录跳过原因，并有独立原生断言时，按原位观察判定。需要实际操作的负向探测不适用。

## Impact Analysis

交付 HTML、执行摘要与登记使用同次结果。既有非空认证断言和未执行项仍按原稿核验。禁止借用后续步骤的读值。实际派发与读值不足分列。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 故障复现 | 双路查询、显式纯准备、原地补图 | 修复前失败 | red1.log、red3.log、red5.log |
| 候选回归 | pytest 定向合成样本 | 上述场景通过 | green1.log、green3.log、green5.log |
| 交付与登记 | test_interactive_assessment.py | 详见本轮候选回执 | receipt-W16r/result.md |

## Safety And Privacy

仅用本机受控证据。核验准备步骤检查状态与执行元数据，不输出认证值。候选文件敏感内容扫描结果随本轮回执记录。

## Risks And Follow-up

本轮未发起浏览器、模型或业务调用，未改历史封存、未安装或发布。仅对应本地候选。现场资格与业务覆盖独立复核。

Refs: #140，N01、N11、N34。
