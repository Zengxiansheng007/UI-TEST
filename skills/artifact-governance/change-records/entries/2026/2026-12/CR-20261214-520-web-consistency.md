# CR-20261214-520 - 核验归档中的步骤证据、旧版和只读补拍

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | artifact-governance |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T20 |
| Baseline | 57a4b638e838dafc238bee6f40550c26e1016897 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-520 |

## Summary

核验归档中的步骤证据、旧版和只读补拍

## Context And Problem

原有盘点可能遗漏补拍回执、历史快照或 Midscene 复核答复，离线恢复后无法查全原有依据。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、scripts/archive_reader.py、scripts/archive_review.py、scripts/artifact_inventory.py、scripts/evidence_history.py、scripts/stage_archive.py、tests/test_evidence_history.py | T20 | 核验归档中的步骤证据、旧版和只读补拍 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

按本批阶段识别旧版、答复和只读补图。用执行方原有证据读取器独立核实对象、时点和图片归属，核查原件与补拍索引的一致性，归档读取时只使用包内对象。异常转待核，保留旧包的核验范围。

## Impact Analysis

原有盘点可能遗漏补拍回执、历史快照或 Midscene 复核答复，离线恢复后无法查全原有依据。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地历史及证据联验 62 项，另以一次性合成阶段核对预期修订后归档、恢复及原版保留。 |
| 结构与记录 | validate_create_skill.py skills/artifact-governance --require-change-records | 见分票验收 | T20 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T20 验证记录。

## Risks And Follow-up

仅隔离合成验证。不得将试验批准用于其他运行或真实工作副本。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T20
