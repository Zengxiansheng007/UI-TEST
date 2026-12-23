# CR-20261224-166 - 两路探索按需复核并保留适用意见

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, references-and-assets, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #166 |
| Baseline | 641ceb2db69b554056a58561e7d58985f2cbbc79 |
| Author | Codex |
| Related Records | #164、#165 |

## Summary

两路探索按需复核并保留适用意见。

## Context And Problem

探索原先默认等待双检，调整局部预期后整批意见失效。原生断言实测值未进入盲判材料。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | #166 | 两路探索按需复核并保留适用意见 |
| references/appearance-review.md | #166 | 两路探索按需复核并保留适用意见 |
| references/business-review.md | #166 | 两路探索按需复核并保留适用意见 |
| references/review-progress.md | #166 | 两路探索按需复核并保留适用意见 |
| scripts/__init__.py | #166 | 两路探索按需复核并保留适用意见 |
| scripts/appearance_review.py | #166 | 两路探索按需复核并保留适用意见 |
| scripts/business_review.py | #166 | 两路探索按需复核并保留适用意见 |
| scripts/dual_review.py | #166 | 两路探索按需复核并保留适用意见 |
| scripts/review_panel.py | #166 | 两路探索按需复核并保留适用意见 |
| scripts/review_scope.py | #166 | 两路探索按需复核并保留适用意见 |
| scripts/stage_report.py | #166 | 两路探索按需复核并保留适用意见 |
| tests/test_batch_reader.py | #166 | 两路探索按需复核并保留适用意见 |
| tests/test_business_review.py | #166 | 两路探索按需复核并保留适用意见 |
| tests/test_dual_review.py | #166 | 两路探索按需复核并保留适用意见 |
| tests/test_report_lifecycle.py | #166 | 两路探索按需复核并保留适用意见 |
| tests/test_requested_reviews.py | #166 | 两路探索按需复核并保留适用意见 |
| tests/test_timeline.py | #166 | 两路探索按需复核并保留适用意见 |

## Decision And Alternatives

复用原有双检收件、封存、原件与运行登记，允许逐类请求。独立判断与批末异常分列。

## Detailed Change

按实际请求登记并核对独立意见。观点分歧提交用户，不能自行改变业务或 V5。按尝试、步骤、图、预期及裁决比较原件范围，只复查失效项与其整例结论。正式重建仍独立双检。

## Impact Analysis

两路探索可先交付日常链接。缺失意见如实标明。正式双检与 Playwright V5 保持原边界。

## Validation Evidence

离线演练任务为“从同批报告查已请求的意见，补齐变更步骤后再次核对原范围”。本地证据在 checks/166/implementation。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 探索按需与局部变更 | pytest 受控回归 | 未请求、单类、局部复查与目录查回通过 | green-default.txt、green-scope-r2.txt、green-catalog.txt |
| 盲判与正式对照 | pytest 离线材料 | 实测值、意见和原判分列、正式双检及重建副本通过 | green-business.txt、green-copy.txt |
| 结构和变更记录 | validate_create_skill.py 普通及 --require-change-records | 以候选校验输出为准 | execution-report-base.txt、execution-report-strict.txt |

## Safety And Privacy

仅使用隔离离线样本与已准许的本地原件。新增行扫描见 scan.json。无业务操作、对外传输或安装。

## Risks And Follow-up

测试替身仅验证接口。独立新上下文、人工判断与实开图片由整票验收另行核对。

Refs: #117, #166
