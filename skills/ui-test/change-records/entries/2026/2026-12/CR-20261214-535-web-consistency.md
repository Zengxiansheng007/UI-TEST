# CR-20261214-535 - 已确认测试 POC 留存业务原文并隔离认证画面

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T35 |
| Baseline | c20740f3c9d046051fd9b91dd2eb91a73ce5d8f8 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-535 |

## Summary

已确认测试 POC 留存业务原文并隔离认证画面

## Context And Problem

计划一律要求打码，现场读数可被替换，采集可能遮蔽业务名或保存登录画面。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md、schemas/ui-test-packet-v3.schema.json、scripts/interactive.cjs、scripts/interactive_monitor.cjs、scripts/poc_boundary.cjs、scripts/ui_test_core/interactive_flow.py、scripts/ui_test_core/interactive_projection.py、scripts/ui_test_core/packet_validator.py、scripts/ui_test_core/poc_evidence.py、scripts/ui_test_core/workflow.py、tests/poc_sample.cjs、tests/test_poc_evidence.py | T35 | 已确认测试 POC 留存业务原文并隔离认证画面 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

计划与已批准请求核对同一测试项目和来源，登录专用本机路径与业务回读分离，采集前后复查边界，无法隔离则记录缺证停点。历史标记保持。

## Impact Analysis

计划一律要求打码，现场读数可被替换，采集可能遮蔽业务名或保存登录画面。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_poc_evidence.py 覆盖 16 项，瞬时失效另见 green-transient.log。原计划、交互与 Packet 回归见 T35 的 green-plan.log、green-runtime.log。受控页面另验。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T35 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T35 验证记录。

## Risks And Follow-up

首例只读交互路径。实际服务输入与其他取图入口分别验收。未作安装。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T35
