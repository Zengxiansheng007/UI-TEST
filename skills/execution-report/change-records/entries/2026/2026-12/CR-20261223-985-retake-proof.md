# CR-20261223-985 - 代表图与报告核对同一条补拍链

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 · #165 · 448973a 规格复审第 6 项 |
| Baseline | cd2cb695e03ca27d4e3b97063b047e79bbea7cdc |
| Author | Codex |
| Related Records | CR-20261223-965 |

## Summary

同一步先核实补拍身份，再选择能证明当时状态的代表图。保留未获采信的原图和缺口。

## Context And Problem

同一次尝试里，首拍落盘失败，第二张补拍指向不同文档，第三张原图合格。原判定记录了缺图，正文却因第二张被指定为首选而常显它。还发现有状态冲突的补拍会在复核材料重新获得修复标记。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/page_proof.py | 时点和原图质量 | 提取同一步补拍链判断，核状态、文档、请求、复核和时间 |
| scripts/stage_report.py | 选图与原件索引 | 先核补拍依据，未采信的图片仅供参考，不替换合格图 |
| scripts/review_repairs.py | 复核引用 | 复用原地补拍配对，保留封存、缺失原因、原图内容复核要求 |
| scripts/observations.py | 只读重建 | 回执存在原文档及状态字段时逐项核对 |
| tests/test_report_step_facts.py、test_repair_review.py、test_page_evidence.py | 公开报告与重建接口 | 两路反例、正常首选、跨状态和回执身份校验 |

## Decision And Alternatives

复用整页核验规则，保留正常指定图的优先级。无状态字段的历史原件沿用已有判断。只在报告的派生数据中限制错误的补拍图。

## Detailed Change

同一步的补拍须对应原失败请求，不能借用其他请求或复用原请求编号。原地修复要有原文档、匹配的状态和复核，补拍不早于修复。稳定重访仍由执行方提供原授权和可追溯记录。未获采信的补拍不再参与代表图和普通预览的直接证据排序。

## Impact Analysis

探索和正式共用报告展示。保留来源图片和顺序、普通原图、正式 V5 判定与原有封存要求。未改采集方式和授权边界。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 双路公开报告 | pytest test_report_step_facts.py | 原 8 项失败，2 项有效对照通过，修复后相关 12 项通过 | checks/165/cd2cb69/red.log、green.log |
| 同一状态与请求 | pytest test_repair_review.py 等 | 新增 3 处失败，修复后相关 25 项通过 | red-review.log、green-review.log |
| 同一回执 | pytest test_page_evidence.py | 修前漏报不一致，修复后纳入 150 项通过 | red-receipt.log、regression.log |
| 包及变更 | validate_create_skill.py 与 --require-change-records | 结果见候选校验记录 | package.log、records.log |

## Safety And Privacy

新增测试只使用合成标识和占位图。差异敏感字段扫描见本机 checks/165/cd2cb69/scan.json。没有新模型请求和业务操作。

## Risks And Follow-up

本轮核实的是证据选取及显示。没有核实现场像素可读性、真实写入或宿主晋级，不能用受控样本代替独立现场结论。

Refs: #117, #165
