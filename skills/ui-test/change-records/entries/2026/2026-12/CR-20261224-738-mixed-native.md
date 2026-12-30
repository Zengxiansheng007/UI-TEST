# CR-20261224-738 - 同版原稿同时绑定业务项和指定技术项

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.3 · #170 双轴复审 |
| Baseline | 243226f1993a7f02b5f774dc1058216995399187 |
| Author | Codex |
| Related Records | CR-20261224-731 |

## Summary

同版原稿同时绑定业务项和指定技术项。

## Context And Problem

预检仅允许绑定业务字段，指定技术项被拒。列表预检和采集也将标题和字段总数混为一谈。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/ui-test/scripts/ui_test_core/case_results.py | original_requirements | 核对业务及技术字段全集和判据 |
| skills/ui-test/scripts/ui_test_core/display_order.py | allowed、project_order | 独立识别标题和同版技术项 |
| skills/ui-test/scripts/interactive_native.cjs | readNative | 采集列表前核准原生标题用途 |
| skills/ui-test/tests/test_original_requirements.py | 批量与交互 | 拒绝删项、改用途和篡改判据 |
| skills/ui-test/tests/test_native_order.py | 列表预检 | 拒绝无绑定的附加项 |
| skills/ui-test/tests/native_order.test.cjs | 原生列表 | 技术项缺失不能替代标题 |

## Decision And Alternatives

逐项比对原稿、计划和原生证据。计划的技术项不能替代业务义务，选填诊断不增加执行动作。

## Detailed Change

允许同版计划准确携带业务项和技术项。列表仍要求唯一必需业务标题，附加值限定为绑定的技术项，投影保留标题 ID。

## Impact Analysis

仅影响 v1.3 原生结果的绑定与列表判定。旧包范围、操作及模型可见权限不变。

## Validation Evidence

本轮本地任务为“核对唯一列表标题以及同版原稿中业务和指定技术读值”。证据相对 checks/170/review-243226f/repair。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 受控正反检查 | pytest 或 node --test，参数在日志首行 | 通过 | bound-red.log、original-green.log、po-green.log、no-green.log |
| Skill 包和索引 | validate_create_skill.py 常规及 --require-change-records | 见候选日志 | package-738-base.log、package-738-strict.log |

## Safety And Privacy

仅隔离合成输入。新增内容敏感项检查见 scan.json。无真实业务、模型或外部服务。

## Risks And Follow-up

受控 SDK 形状只能验本地入口、证据和判定。真实运行、完整套件和 PR 检查分开登记。

Refs: #117、#170
