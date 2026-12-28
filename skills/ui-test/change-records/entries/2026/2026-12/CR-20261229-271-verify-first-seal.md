# CR-20261229-271 - 首次封存前复核实际判定版本

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff, safety-and-governance |
| Source | #117 v1.4，#197、#198、#199 集成复审 |
| Baseline | f6c7ec30a3b383a74269718355219cd084ccd4c0 |
| Author | Codex |
| Related Records | CR-20261229-231 |

## Summary

对已有任务绑定的交互式运行，核对首次判定时和写入封存记录前所用的实际候选。

## Context And Problem

接收操作原件和交付报告可以在不同进程执行。两者之间更换判定脚本时，旧逻辑仍会把新判据给出的结果封存到原版任务名下。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_publish.py | finish | 在计算判定及首次封存前分别核对原任务绑定 |
| references/interactive-exploration.md | 版本和重发 | 说明只恢复原版本交付，不再派发业务 |
| tests/test_task_progress.py | 版本变化 | 两条路线的判定入口与 Chrome 复原后交付 |

## Decision And Alternatives

沿用已有 bind 和 same，直接比较运行目录的原预约。仅靠派发时核实无法覆盖延迟发布。保留旧版未绑定记录和既有封存的原核实路径。

## Detailed Change

版本不符时拒绝首次封存，保留原操作回执、预算、原始预约及已发生效果。恢复原候选后仅交付该次运行，不能再点击。

## Impact Analysis

两路共用交付函数。检查仅在本机读取候选及原任务内容，不改变页面操作、业务断言或用例范围。

## Validation Evidence

隔离证据目录为 checks/T271。均为本地受控样本。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | pytest test_task_progress.py | 原实现三项均未能拒绝判定版本漂移 | red2.log |
| 修复 | pytest test_task_progress.py | 8 项通过 | green.log |
| 关联回归 | 定向交付、兼容及复核用例 | 7 项通过，304 项未选 | compat.log |
| 包校验 | validate_create_skill.py | 常规及变更记录检查分别保留 | skill.txt、records.txt |

## Safety And Privacy

只读合成回执。测试使用临时副本，无真实登录、模型调用或业务写入。增量敏感字面量检查见 scan.txt。

## Risks And Follow-up

原候选缺失时需先找回对应脚本才能首次发布。已封存的历史记录仍按原有验证规则读取。本次没有变更宿主安装或权限。

Refs: #117, #197, #198, #199
