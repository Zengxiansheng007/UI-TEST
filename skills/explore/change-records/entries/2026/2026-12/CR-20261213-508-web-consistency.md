# CR-20261213-508 - Midscene 关联审核、原对象重核和中断接续

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T08 |
| Baseline | e5e71c36e6dbe6125a96c51380cf6e3d199afa68 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-508 |

## Summary

Midscene 关联审核、原对象重核和中断接续

## Context And Problem

标准入口依次执行各用例，没有建立关联调用与一次性写入约束，也不能在原步骤保留纯读与二次确认。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/exploration-delivery.md、scripts/exploration_stage.cjs、scripts/linked_stage.cjs、scripts/page_actions.cjs、scripts/publish_observations.py、scripts/stage_capture.cjs、scripts/stage_monitor.cjs、scripts/stage_monitor.py、tests/linked_stage.test.cjs | T08 | Midscene 关联审核、原对象重核和中断接续 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

标准主入口和独立探索入口复用同一已选套件的关联时间线、接续对账和写入账。每步重读当前页面事实和权限。纯读不产生点击，双确认保留两次 SDK 调用但只登记一项业务写入。失败或未知时停止依赖步骤，独立例另开窗口。 新旧子动作回执均可在报告中查看。旧版只展示能核实的字段，来源冲突时不采信自动操作。

合入已通过的整页采集后，审核提交前图取自确认框已出现、二次守卫之前。只允许重新核实过的切页结果以新文档身份采集。工具回执失联后保留未知，不用最终画面替代即时回执。

## Impact Analysis

标准入口依次执行各用例，没有建立关联调用与一次性写入约束，也不能在原步骤保留纯读与二次确认。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | node --test skills/explore/tests/linked_stage.test.cjs 及本机合成页对照。工作区工单 T08 验收记录另列各组实测。 test_timeline.py、test_business_review.py 回归及已采集原件只读恢复。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | T08 结构验证日志 |

集成验证另见 T08 的整页时点、回读与换页样本。初次独立样本生成报告时缺少子动作兼容字段，已保存原件并另行只读重建。

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T08 验证记录。

## Risks And Follow-up

隔离样本使用明确标识的替代执行器，未调用真实模型、访问客户系统或更新安装。目标由真实 SDK 自行定位，运行后还需独立核实业务效果。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T08
