# CR-20261222-811 - 探索报告按原稿与读值给出四项结论

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #158 T40 |
| Baseline | b051af3 |
| Author | Codex |

## Summary

探索报告按原稿与读值给出四项结论

## Context And Problem

旧通过字段合并了执行、业务和额外异常。新版需从批准原稿独立核验结果，原件与旧判不动。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、four_results.py、observations.py、stage_report.py、business_step.py、acceptance.py、review_report.py、__init__.py、tests/test_four_results.py | 探索交付 | 探索报告按原稿与读值给出四项结论 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

对 v1.3 原稿分列执行进度、业务结果、异常与复核、证据质量。原步骤与每次尝试保留可核来源，漏验为未判定，已证不符优先。

Q5 复核补充（基线 bb97974）：初稿把逐项断言放在整例开头，输入与截图旁缺少对应结果。改为每步正文逐项显示业务预期、实际、判定及缺口。整例仅展示四项汇总。技术检查、定位器和监测依据保留在本步折叠区。视口原图与整页截图缺口分别保留，同一步缺少其中一种时仍能查看另一种的证据。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | pytest skills/execution-report/tests/test_four_results.py 及本包变更记录校验 | 13 项四项判定测试通过，目录、报告与异常复核回归共 16 项通过。三包候选校验 0 发现。目录回归曾因同名变量失败 3 项，修复后 4 项全过。 | 合成样本及受控回执，未作为真实业务验收 |
| Q5 定向复核 | pytest test_four_results.py、test_business_step.py、test_report_step_facts.py、test_chrome_progress.py，排除 transfer、later_attempt、rejects、first_guard | 52 项通过，5 项未选 | 首轮逐步位置断言缺少 stock-0。修复后验证逐步归属、假值零值、漏项、技术检查全部达标仍无业务断言，以及视口与整页缺口。 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #158
