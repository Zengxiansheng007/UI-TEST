# CR-20261221-732 - 以首返和持久查回核对新增行时间

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117 规格复核，第 238 行的本机时间对照 |
| Baseline | 1cd19e8 |
| Author | Codex |
| Related Records | CR-20261221-731 |

## Summary

对主动声明的新增列表时间断言，优先使用服务器时刻，缺失时在独立查回闭合后核验本机两端时间差。

## Context And Problem

先前缺少服务器时刻就会一直待核。读取首次列表时，尚无终步的唯一查回原件，无法提前判断时间。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | 写后采集 | 显式启用时记录首次返回毫秒 |
| scripts/ui_test_core/interactive_projection.py | 动作与持久查回 | 关联本次执行器时刻、成功信号及查回原件 |
| scripts/ui_test_core/interactive_publish.py | 发布 | 在原查回核验后生成新增列表比较 |
| scripts/ui_test_core/display_order.py | 策略与复算 | 同一标题、首发、身份列和唯一对象核回后比较两端时间 |
| references/interactive-exploration.md | 可选时间策略 | 描述新增字段及适用范围 |
| tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | 合成回归 | 两端边界、缺证、服务器优先及串行查回 |

## Decision And Alternatives

复用执行器原件、同页读取与持久查回。将时间判定留到阶段发布时，拒绝宿主直接提供最终是否通过。

## Detailed Change

首次返回时刻须在真实调用和写后独立核验间。比对本次成功事件、首行与末步完整查询，查回次数和身份列按冻结策略确定。两端绝对差均在容限内才通过。超限失败，缺证待核。报告读值仅加入原始时刻，计算差值另存。

## Impact Analysis

限于显式配置的测试数据新增列表。原始监测、未确认账本、停止点、写入与后续授权范围保持不变。编辑、未配置场景及历史封存无需迁移。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 定向合成回归 | python -B -m pytest -o pythonpath=scripts tests/test_interactive_publish.py -k display_order | 7 项通过 | 受控开关、两端边界及一次写入两次唯一查回，target3.log |
| 双路线原时刻 | 既有回执投影用例正常和过早信号 | 4 项短目录复测通过 | 首轮长目录超出产物路径预算，原入口保持，short.log |
| 适配及隐私 | 纯数据运行核对 | 通过 | 两项接线、产品增量摘要和敏感模式扫描，wiring.log |
| 变更记录 | create-skill 静态及记录检查 | 本地候选 | 运行时提升另验 |

## Safety And Privacy

仅使用合成值和受控样本。未增加动作、模型调用、网络请求或重试。首行原值遵循既有测试数据和登录隔离约束。

## Risks And Follow-up

真实双路线、实际 PR 和整套回归仍需在整合后独立核实。原候选没有运行时提升契约，本次未增加安装或发布授权。

Refs: #117
