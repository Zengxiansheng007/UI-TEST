# CR-20261224-735 - 按介质内证据复算两路阶段判定

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | artifact-governance |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.3 · #170 双轴审查 |
| Baseline | 5cc4f772a8121a4c5827fb27bfa7070a080beffa |
| Author | Codex |
| Related Records | #170 |

## Summary

按介质内证据复算两路阶段判定。

## Context And Problem

旧版复核漏掉原件依赖、版本统计和完整历史身份。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/artifact-governance/tests/test_archive_review.py | #170 | 按介质内证据复算两路阶段判定 |
| skills/artifact-governance/tests/test_evidence_history.py | #170 | 按介质内证据复算两路阶段判定 |

## Decision And Alternatives

继续从已核实的原件按项判定。任一项缺证时保留缺口，不能用整步状态代替逐项来源。

## Detailed Change

在盘点和离线查验中核对阶段内原始 JSON、投影摘要和原件摘要，隔离重建后使用同版判定和历史答复。按页头完整运行号与阶段核对旧 HTML。

## Impact Analysis

已封存的原始观察和审批范围不变。历史查询及下游判断按各自原始来源复核。

## Validation Evidence

本地受控任务为“核对本次报告结论和可复用的原件”。证据相对 checks/170/review-f052977/repair。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 受控正反检查 | pytest 或 node --test，参数在日志首行 | 通过 | snapshot-green.log、archive-green.log |
| Skill 包和索引 | validate_create_skill.py 常规及 --require-change-records | 见候选日志 | package-735-base.log、package-735-strict.log |

## Safety And Privacy

仅隔离合成输入。新增内容敏感项检查见 scan.json。不调用真实业务、模型或外部服务。

## Risks And Follow-up

仅验证本地候选行为。对应现场资格、完整套件和正式 PR 另行核对。

Refs: #117、#170
