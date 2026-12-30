# CR-20261219-720 - 逐步交付已核验的业务数据

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | 用户要求在探索报告逐步显示实际数据 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a 及本地 CR-20261218-719 候选 |
| Author | Codex |
| Related Records | CR-20261218-719 |

## Summary

Chrome 与 Midscene 交互流程按动作保留适配器核实的业务字段，再按原步骤交付。

## Context And Problem

输入解析早于派发。历史宿主在派发后检查实际值，核验结果未传给报告。计划、预期和无关控件读值不能证明本次输入。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | 交互回调 | 核对动作、原输入和本地凭据筛查 |
| scripts/ui_test_core/interactive_projection.py | 已核验回执 | 合并原步骤业务字段、保留同名多值 |
| references/interactive-exploration.md | 适配约定 | 定义可见数据范围、来源、缺值行为 |
| tests/interactive_business_data.test.cjs, tests/test_interactive_business_data.py | 离线回归 | 合成输入、异常边界与两条路线的回执投影 |

## Decision And Alternatives

沿用已冻结的宿主和原始动作回执。只接受明确回传的数据，不遍历表单、不从计划提取值、不增加页面操作。

## Detailed Change

填入原值必须与当次工具解析值严格相等。由适配器确认可见的选项或状态。无数据仅在全部已执行动作明确确认时输出空对象。未采集则不新增字段。报告使用原用例、原步骤和原尝试。

## Impact Analysis

没有改变原步骤的派发、写入、核验与结果依据。展示数据只在已授权的测试数据 POC 交互流程生效。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Node | node --test | 28 项通过 | 数据边界、同页读值及关联对象 |
| 路径 | pytest | 默认临时目录超长 | 复现 E_ARTIFACT_PATH_BUDGET，改用独立短目录 |
| Python | pytest | 245 项通过 | 合成双路线回执和步骤级合并 |
| 结构和变更记录 | validate_create_skill.py 及 --require-change-records | validated-candidate | P0、P1、P2 均为 0 |
| 增量检查 | 样例人工核对、敏感模式及空白检查 | 通过 | 未发现凭据或业务原件 |

## Safety And Privacy

登录、保密引用与未派发业务值不能进入展示字段。增量样例只使用合成数据。筛查不通过或未明确返回则省略。

## Risks And Follow-up

适配器负责区分可见业务值与隐藏内容，选择项必须由同页实际状态核实。旧宿主不自动补值。离线回归不代表网页操作、授权、模型调用或实际业务验收。

Refs: CR-20261218-719
