# CR-20261224-169 - 分开提交代理争议与原始异常答复

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | review |
| Change Type | changed |
| Scope | core-skill-md, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #166 |
| Baseline | 641ceb2db69b554056a58561e7d58985f2cbbc79 |
| Author | Codex |
| Related Records | #164、#165 |

## Summary

分开提交代理争议与原始异常答复。

## Context And Problem

原入口易混淆复判争议与异常发生项。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | #166 | 分开提交代理争议与原始异常答复 |

## Decision And Alternatives

复用原有双检收件、封存、原件与运行登记，允许逐类请求。独立判断与批末异常分列。

## Detailed Change

各自按原始发生项收取用户答复。可靠反证同对象同层级核对，按受影响范围复查。

## Impact Analysis

两路探索可先交付日常链接。缺失意见如实标明。正式双检与 Playwright V5 保持原边界。

## Validation Evidence

离线演练任务为“从同批报告查已请求的意见，补齐变更步骤后再次核对原范围”。本地证据在 checks/166/implementation。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 探索按需与局部变更 | pytest 受控回归 | 未请求、单类、局部复查与目录查回通过 | green-default.txt、green-scope-r2.txt、green-catalog.txt |
| 盲判与正式对照 | pytest 离线材料 | 实测值、意见和原判分列、正式双检及重建副本通过 | green-business.txt、green-copy.txt |
| 结构和变更记录 | validate_create_skill.py 普通及 --require-change-records | 以候选校验输出为准 | review-base.txt、review-strict.txt |

## Safety And Privacy

仅使用隔离离线样本与已准许的本地原件。新增行扫描见 scan.json。无业务操作、对外传输或安装。

## Risks And Follow-up

测试替身仅验证接口。独立新上下文、人工判断与实开图片由整票验收另行核对。

Refs: #117, #166
