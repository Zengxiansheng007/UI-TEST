# CR-20261213-416 - 核对归档时的复核原件及结论

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | artifact-governance |
| Change Type | fixed |
| Scope | core-skill-md / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UI-TEST #114 T16 |
| Baseline | f92eb08 |
| Author | Codex |
| Related Records | CR-20261213-411、CR-20261213-413、CR-20261212-112 |

## Summary

盘点绑定答复和本次探索计划，从归档副本的观察及步骤重算复核，逐项核对规划、报告和有效结论。恢复入口标明原判组数、发生次数和答复版次。

## Context And Problem

盘点遗漏答复历史。常规 Chrome 交付使用计划摘要而非脚本绑定，报告以执行进度和复核结果呈现。旧归档逻辑无法核对相关批次。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、scripts/artifact_inventory.py、scripts/archive_reader.py、scripts/archive_review.py、tests/test_archive_review.py | 核对归档时的复核原件及结论 | 盘点绑定答复和本次探索计划，从归档副本的观察及步骤重算复核，逐项核对规划、报告和有效结论。恢复入口标明原判组数、发生次数和答复版次。 |

## Decision And Alternatives

重用在用套件的计划、证据、复核和报告判定。历史原件保持原始字节，按归档映射核对当时路径。

## Detailed Change

盘点绑定答复和本次探索计划，从归档副本的观察及步骤重算复核，逐项核对规划、报告和有效结论。恢复入口标明原判组数、发生次数和答复版次。 旧批次缺少复核记录时不补造结论。恢复不重开业务。

## Impact Analysis

关联 artifact-governance、evidence、review、run-catalog。保留原授权、工作副本与可重建的目录。对外仅转述已脱敏结论。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 归档与恢复 | pytest skills/artifact-governance/tests/test_archive_review.py | 12 项通过，余 1 项补足阶段归属后复测通过 | green3.log、green4.log |
| 真实衍生样本 | T13 多用例副本、受控答复、隔离恢复 | 保留单次运行与原件 | 本机 T16 br/audit.json、d/offline.json、er/crossdrive.json |
| 包校验 | validate_create_skill.py skills/artifact-governance --require-change-records | validated-candidate，P0/P1/P2 均为零 | T16 validate.log |

离线入口与历史恢复 15 项通过。review、evidence、run-catalog 等 28 项联动回归首次受控命令超时，延长命令时限后通过。未运行可能联外的全仓测试。新增行扫描无敏感候选。见本机 T16 legacy.log、downstream-v.log、validate.log。

## Safety And Privacy

未修改真实工作副本、全局安装或客户环境。仅使用隔离样本。变更敏感项扫描见本机 T16 记录。

## Risks And Follow-up

未验证客户环境和外部模型。本机结果仅为候选证据，不授予发布、全局安装和业务执行权限。

Refs: UI-TEST #114 T16, Q008, N12, N14, N17.
