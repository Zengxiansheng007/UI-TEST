# CR-20261221-731 - 独立核对可继续的列表展示断言

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117 规格复核，列表差异未纳入标准统计 |
| Baseline | 67c1cb5f3f53f5b98e3e792394d9d7668475ec3b |
| Author | Codex |
| Related Records | CR-20261220-728 / CR-20261221-730 |

## Summary

仅对主动声明的测试数据只读步骤，独立复算列表原值并纳入标准步骤结果。

## Context And Problem

标题可核实仍可能存在条目倒序。普通读值还承担写入后的只读查回，直接追加失败检查可能提前阻断安全查回。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | 末次读值 | 只在受控业务面保存计划声明的原值 |
| scripts/ui_test_core/interactive_flow.py | 计划核对 | 限定单独的标题读值 |
| scripts/ui_test_core/display_order.py | 比较 | 依策略复算，不采信宿主结论 |
| scripts/ui_test_core/interactive_projection.py | 阶段投影 | 保留停点、展示检查与原值 |
| references/interactive-exploration.md | 列表断言 | 说明可选策略、宿主输入和范围 |
| tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | 受控回归 | 开关、顺序、时间、缺证和查回 |

## Decision And Alternatives

现有标题检查继续约束目标与后续动作。只将展示比较加入报告投影，保留其他依赖校验。

## Detailed Change

按冻结策略检查列、行序、分页、筛选和显示时间。未知或同值无法区分时不计入通过。保留原监测、查回和原始封存，关闭时无附加事件。

## Impact Analysis

只影响选择此策略的交互式 POC 只读步骤，保持已有 P1、普通执行、写入控制和历史证据。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 定向回归 | python -B -m pytest -o pythonpath=scripts tests/test_interactive_publish.py -k display_order | 5 项通过 | 正常、倒序、同值、开关及边界对照，target4.log |
| 首轮诊断 | 测试入口及路径 | 已纠正 | 最初缺少脚本导入根，随后自动生成的长目录触达路径限制。指定导入根，使用短临时目录，原路径上限保持不变 |
| 接线与敏感信息 | 新增行检查及合成列表 | 通过 | 输入摘要、时区与排序原值对照，wiring2.log |
| 变更记录 | create-skill 静态检查 | 候选通过 | 记录检查未见高优先级问题，未进行运行时提升 |
| 主机提升预检 | --require-gate-contract | 缺少 gate-contract.json | 基线缺少主机提升声明，P1 一项。未更改宿主授权或填写无门承诺 |

## Safety And Privacy

仅合成业务字段，沿用 POC 边界，不增加调用及外发。新增行未命中检查的凭据、绝对路径及项目标识模式。首次检查将示例网址的协议尾部误认作盘符，修正盘符边界后通过。

## Risks And Follow-up

真实业务及独立双审另验。需在整合后核对计划、适配和套件的实际版本。仅做定向回归，未运行完整隔离套件、实际 PR 检查或安装。

Refs: #117
