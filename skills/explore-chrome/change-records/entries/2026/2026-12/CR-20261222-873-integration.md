# CR-20261222-873 - 按必验事实保护 Chrome 当前页面

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance, references-and-assets |
| Source | UI-TEST #117 v1.3 · #165 |
| Baseline | 12c9b5a + 1da3c13 + efd51ed |
| Author | Codex |

## Summary

按必验事实保护 Chrome 当前页面

## Context And Problem

辅助图采集失败会误停已确认步骤，而唯一必验原图缺失时单凭读值又可能误判通过。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/explore-chrome/references/p0-runtime.md, skills/explore-chrome/scripts/chrome_pages.cjs, skills/explore-chrome/tests/attribution.cjs, skills/explore-chrome/tests/chain_sample.cjs, skills/explore-chrome/tests/onsite.test.cjs | 探索交付 | 按必验事实保护 Chrome 当前页面 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

从已批准计划与同版原稿识别唯一必验整页，普通图采集失败保留原缺口与写前检查，不因此跳过已批准动作。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | onsite.test.cjs、scrollbar_capture.test.cjs、test_linked.py、test_original_page.py。仅离线合成回归，分组结果见本地 checks/165 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #165
