# CR-20261224-170 - 归档测试明确声明双检请求

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | artifact-governance |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 v1.3 与 #166 |
| Baseline | 641ceb2db69b554056a58561e7d58985f2cbbc79 |
| Author | Codex |
| Related Records | #164、#165 |

## Summary

归档测试明确声明双检请求。

## Context And Problem

历史样本预设任何探索重建均需双检。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/test_evidence_history.py | #166 | 归档测试明确声明双检请求 |

## Decision And Alternatives

复用原有双检收件、封存、原件与运行登记，允许逐类请求。独立判断与批末异常分列。

## Detailed Change

在隔离测试中先申请双检，再保留原有历史快照、重建与恢复的全部断言。未修改归档产品。

## Impact Analysis

两路探索可先交付日常链接。缺失意见如实标明。正式双检与 Playwright V5 保持原边界。

## Validation Evidence

离线演练任务为“从同批报告查已请求的意见，补齐变更步骤后再次核对原范围”。本地证据在 checks/166/implementation。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 探索按需与局部变更 | pytest 受控回归 | 未请求、单类、局部复查与目录查回通过 | green-default.txt、green-scope-r2.txt、green-catalog.txt |
| 盲判与正式对照 | pytest 离线材料 | 实测值、意见和原判分列、正式双检及重建副本通过 | green-business.txt、green-copy.txt |
| 结构和变更记录 | validate_create_skill.py 普通及 --require-change-records | 以候选校验输出为准 | artifact-governance-base.txt、artifact-governance-strict.txt |

## Safety And Privacy

仅使用隔离离线样本与已准许的本地原件。新增行扫描见 scan.json。无业务操作、对外传输或安装。

## Risks And Follow-up

测试替身仅验证接口。独立新上下文、人工判断与实开图片由整票验收另行核对。

Refs: #117, #166
