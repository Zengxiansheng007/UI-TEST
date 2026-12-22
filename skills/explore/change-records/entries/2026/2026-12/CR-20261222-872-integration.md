# CR-20261222-872 - 按必验事实保护 Midscene 当前页面

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance, references-and-assets |
| Source | UI-TEST #117 v1.3 · #165 |
| Baseline | 12c9b5a + 1da3c13 + efd51ed |
| Author | Codex |

## Summary

按必验事实保护 Midscene 当前页面

## Context And Problem

辅助图采集失败会误停已确认步骤，而唯一必验原图缺失时单凭读值又可能误判通过。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/explore/references/exploration-delivery.md, skills/explore/scripts/stage_capture.cjs, skills/explore/tests/linked_stage.test.cjs, skills/explore/tests/onsite_mid.test.cjs | 探索交付 | 按必验事实保护 Midscene 当前页面 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

只有明确必验原图且下一步将丢失唯一现场时，才因缺图暂停。保留读值并区分缺图与未执行。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | onsite_mid.test.cjs、linked_stage.test.cjs、test_standard_originals.py。仅离线合成回归，分组结果见本地 checks/165 | 见本地候选检查记录 | 合成样本及原回执副本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #165
