# CR-20261228-856 - 原步骤呈现首次首页可见行序

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff |
| Source | UI-TEST #117 v1.4，#196 T56，W035、H20 |
| Baseline | 2f6b17f94badd9a9c7e127a7e7000e9c570fed03 |
| Author | Codex |
| Related Records | ui-test CR-20261224-281 |

## Summary

两条原生路线共用基准与首返表格，原步骤保留原件，登记复核沿用同一比较结果。

## Context And Problem

原列表以 JSON 展示，未交代同显行位置、变化与身份限制。

## Sections Changed

- scripts/four_results.py 在原步骤展示两次列表、比较范围及限制。
- tests/test_native_receipts.py 验证两路报告与只读登记。

## Decision And Alternatives

保留旧计划的复算约定。新计划只在原生只读核验中启用逐位置比较。用序列保留重复次数，用可靠标识补足个体先后。主动查询无法还原已消失的首次列表。

## Detailed Change

操作前的默认筛选和分页限定比较范围。创建时保留容量内的旧行，编辑时移除唯一旧行再提升。已证差异优先，无法归因的项单独未判定。原执行者的原生断言、首次原值和登记结果分别保留。

## Impact Analysis

影响新声明的双路线只读步骤及原步骤呈现。既有原生回读、身份核实和写入次数约束保持独立。

## Validation Evidence

- 隔离回归范围为 test_native_receipts.py 中两路创建、编辑正例及跨组错位反例，复查报告与只读登记。红绿日志保存在本地 checks/T56。
- 正向测试任务为“创建一条测试公告并改名，分别核对返回首页中的位置，说明能核实的范围”。使用合成记录演练，未调用真实执行器。
- 包结构及变更记录按 validate_create_skill.py --require-change-records 核对，详见 checks/T56/execution-report-skill.txt。

## Safety And Privacy

仅保留合成测试值。脚本和文档的新增行检查凭据模式。判定过程不取网络数据，不增加业务操作。

## Risks And Follow-up

可复位现场两路实跑与 N07、N08、N19 由集成任务另验。本记录不授予安装、写入或宿主接受权限。
