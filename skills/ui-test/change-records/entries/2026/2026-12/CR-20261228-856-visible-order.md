# CR-20261228-856 - 创建与编辑的首次首页逐位置比较

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff / references-and-assets |
| Source | UI-TEST #117 v1.4，#196 T56，W035、H20 |
| Baseline | 2f6b17f94badd9a9c7e127a7e7000e9c570fed03 |
| Author | Codex |
| Related Records | ui-test CR-20261224-281 |

## Summary

计划指定可见范围后，保留基准与首返、完整列、出现位置、可靠标识和未判定原因。

## Context And Problem

同显行阻断全部行序判定，缺行和局部内容差异可能被当作待核。

## Sections Changed

- scripts/ui_test_core/display_order.py 与 interactive_flow.py 复核计划与列表依据。
- references/interactive-exploration.md 说明采集时点与读法。
- tests/test_visible_order.py 与 native_order.test.cjs 增加双路线及歧义对象对照。

## Decision And Alternatives

保留旧计划的复算约定。新计划只在原生只读核验中启用逐位置比较。用序列保留重复次数，用可靠标识补足个体先后。主动查询无法还原已消失的首次列表。

## Detailed Change

操作前的默认筛选和分页限定比较范围。创建时保留容量内的旧行，编辑时移除唯一旧行再提升。已证差异优先，无法归因的项单独未判定。原执行者的原生断言、首次原值和登记结果分别保留。

## Impact Analysis

影响新声明的双路线只读步骤及原步骤呈现。既有原生回读、身份核实和写入次数约束保持独立。

## Validation Evidence

- 隔离回归范围为 test_visible_order.py、test_native_order.py、native_order.test.cjs、test_interactive_publish.py、visible_identity.test.cjs。红绿日志保存在本地 checks/T56。
- 正向测试任务为“创建一条测试公告并改名，分别核对返回首页中的位置，说明能核实的范围”。使用合成记录演练，未调用真实执行器。
- 包结构及变更记录按 validate_create_skill.py --require-change-records 核对，详见 checks/T56/ui-test-skill.txt。

## Safety And Privacy

仅保留合成测试值。脚本和文档的新增行检查凭据模式。判定过程不取网络数据，不增加业务操作。

## Risks And Follow-up

可复位现场两路实跑与 N07、N08、N19 由集成任务另验。本记录不授予安装、写入或宿主接受权限。
