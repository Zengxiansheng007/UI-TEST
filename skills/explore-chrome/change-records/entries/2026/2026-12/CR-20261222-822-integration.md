# CR-20261222-822 - 独立探索共用套件内的观察器

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 #159 |
| Baseline | 12c9b5a |
| Author | Codex |

## Summary

独立探索共用套件内的观察器

## Context And Problem

Midscene 独立调用原来必须装有 Chrome 探索包，公共观察器应随主套件提供。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/feedback.*, technical.*, monitoring.py, chrome_page.cjs, row_target.cjs, linked_*, write_*, native_dialog.cjs, onsite.cjs, page_evidence.cjs, revisit* | 探索交付 | 独立探索共用套件内的观察器 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

#159 将同页、反馈、技术、取证与关联保护统一归属主套件。独立 Midscene 不再加载另一条路线，Chrome 原导入路径保持可用。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test skills/explore/tests/stage_monitor.test.cjs 和 Chrome 观察器定向回归 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #159
