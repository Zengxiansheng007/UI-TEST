# CR-20261214-514 - 使用本批批准计划和目录核对合成联调回执

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T14 |
| Baseline | ec4598f3196384475fb7ebb7e09633e1e95e905e |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-514 |

## Summary

使用本批批准计划和目录核对合成联调回执

## Context And Problem

原测试在临时目录执行后修改运行身份，导致同一张图片被归到另一运行。写入反馈样本将未获授权的定位视口提示当作整页报告内容。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/step_actions.test.cjs、tests/step_plans.cjs、tests/test_step_actions.py | T14 | 使用本批批准计划和目录核对合成联调回执 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

两个入口均先预留，再在同一批准计划和目录执行受控测试。检查图像原件、摘要、观察封存、归属拒绝、原视口未授权记录，以及提交前、操作返回和最终整页的报告引用。

## Impact Analysis

原测试在临时目录执行后修改运行身份，导致同一张图片被归到另一运行。写入反馈样本将未获授权的定位视口提示当作整页报告内容。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | Node step_actions.test.cjs 7 项及 pytest test_step_actions.py 5 项通过，明细见本机 T14 联调补验。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T14 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T14 验证记录。

## Risks And Follow-up

只调整本包受控测试及其变更记录。未改产品运行入口或报告逻辑，未进行真实浏览器、模型或安装验收。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T14
