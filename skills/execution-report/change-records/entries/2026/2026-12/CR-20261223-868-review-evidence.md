# CR-20261223-868 - 同层级反证更新写入判定

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 #164，实测 C164X01 及独立反证探针 |
| Baseline | d1325802 |
| Author | Codex |
| Related Records | CR-20261223-864, CR-20261223-865, CR-20261223-867 |

## Summary

同层级反证更新写入判定。

## Context And Problem

已改判失败的诊断记录未同步写入生效层，且可接受显式冲突或空白引用。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/four_results.py | 探索与复核 | 同层级反证更新写入判定 |

## Decision And Alternatives

沿用原生操作、真实回执和独立封存核验。缺少对应依据时保留待审，禁止据此推断写入成功或扩大执行权限。

## Detailed Change

核对原始读值内的对象、层级与凭证。只更新原断言对应的写入层，保留初判和其他层，重开从原件恢复。

## Impact Analysis

本轮不更改运行场景、实际写入额度和已交付原件。技术通道保留来源，不凭时间接近或文本相似合并信号。复核答复绑定原批、原项及原稿。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 反证读值与写入层 | pytest test_decisions.py | 5 项通过 | checks/164/implementation/r2-green-conflict.log、r2-green-level.log |
| 交互双端 | pytest test_native_interactive.py | 9 项通过 | checks/164/implementation/r2-green-risk3.log |
| 既有交互与原生判据 | pytest 定向离线回归 | 68 项通过 | checks/164/implementation/r2-legacy-interactive.log、r2-legacy-assessment.log |
| 资源归属与提示 | node --test | 见组合检查日志 | checks/164/implementation/r2-combined-node.log、resource-green.log |
| 原封存与受控对照 | 只读回放与内存副本 | 原判保留，模拟关联单列 | checks/164/implementation/r2-replay.json |
| 变更记录 | validate_create_skill.py --require-change-records | 见候选校验 | checks/164/implementation/r2-strict-execution-report.log |

## Safety And Privacy

浏览器资源关联只输出请求索引。包校验与敏感字段扫描见对应日志和 checks/164/implementation/r2-scan.log。未将真实页面内容写入技能。

## Risks And Follow-up

受控复核和旧封存回读只覆盖本地判据，新候选的真实混批结果由独立运行确认。未更新全局安装。

Refs: #117, #164
