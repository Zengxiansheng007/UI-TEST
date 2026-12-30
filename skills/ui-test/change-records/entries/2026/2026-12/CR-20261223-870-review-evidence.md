# CR-20261223-870 - 验证本步提示与同一写入断连

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 #164，实测 C164X01 及独立反证探针 |
| Baseline | d1325802 |
| Author | Codex |
| Related Records | CR-20261223-864, CR-20261223-865, CR-20261223-867 |

## Summary

验证本步提示与同一写入断连。

## Context And Problem

通用通知只凭组件类型归类。同一写入断连的请求和浏览器资源错误可能重复计入待审。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | 探索与复核 | 验证本步提示与同一写入断连 |
| scripts/interactive_monitor.cjs | 探索与复核 | 验证本步提示与同一写入断连 |
| scripts/ui_test_core/interactive_projection.py | 探索与复核 | 验证本步提示与同一写入断连 |
| scripts/observer/technical.cjs | 探索与复核 | 验证本步提示与同一写入断连 |
| tests/feedback_outcomes.test.cjs | 探索与复核 | 验证本步提示与同一写入断连 |
| tests/test_native_interactive.py | 探索与复核 | 验证本步提示与同一写入断连 |
| tests/resource_failure.test.cjs | 探索与复核 | 验证本步提示与同一写入断连 |

## Decision And Alternatives

沿用原生操作、真实回执和独立封存核验。缺少对应依据时保留待审，禁止据此推断写入成功或扩大执行权限。

## Detailed Change

交互记录保留原生读值对应的文档。用同一动作后的新提示和本步断言核对成功文案，明确禁错时区分新错误和未知提示。仅把与写入未知唯一配对的失败请求和浏览器资源错误列为风险附注。保留独立脚本信号及旧封存判据。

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
| 变更记录 | validate_create_skill.py --require-change-records | 见候选校验 | checks/164/implementation/r2-strict-ui-test.log |

## Safety And Privacy

浏览器资源关联只输出请求索引。包校验与敏感字段扫描见对应日志和 checks/164/implementation/r2-scan.log。未将真实页面内容写入技能。

## Risks And Follow-up

受控复核和旧封存回读只覆盖本地判据，新候选的真实混批结果由独立运行确认。未更新全局安装。

Refs: #117, #164
