# CR-20261229-301 - 让读值提示样本按实际动作声明查询范围

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | #117 v1.4，#199 双路线离线回归 |
| Baseline | f6c7ec30a3b383a74269718355219cd084ccd4c0 |
| Author | Codex |
| Related Records | CR-20261228-821 |

## Summary

给两路读值提示样本声明一次查询，并让原稿、计划和测试回执引用同一个动作。

## Context And Problem

原样本在新建操作计划时没有声明查询编号，且单击计划与合成的三个操作不一致。七个用例在执行读值验证之前被查询范围检查拒绝。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/test_interactive_assessment.py | test_hint_is_bound_to_each_native_result | 构造单次点击，补齐原稿和计划的查询编号。保留提示摘要及预期断言 |

## Decision And Alternatives

修正离线样本。仍然使用当前计划校验，保留旧读值没有提示、提示不匹配、提示丢失以及 Chrome 拒绝提示的对照。

## Detailed Change

将本组交互限定为原计划声明的单次点击。原件和计划对照 action-1。各个变体仅改变原本要考核的读值提示和来源。生产代码、旧版证据读取及查询次数约束未变。

## Impact Analysis

本组只使用临时目录中的合成数据。没有新授权或重放，不修改实际来源和正式结果判定。

## Validation Evidence

证据位于 checks/T59hint。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 初始提示组 | pytest -k test_hint_is_bound_to_each_native_result | 7 项因查询范围缺失失败，其余 25 项通过 | red.log |
| 双路整组 | pytest test_interactive_assessment.py | 220 项全部通过 | green.log |
| 包校验 | validate_create_skill.py | 常规检查及变更记录检查分别保留 | skill.txt、records.txt |

## Safety And Privacy

测试不连接客户页面、浏览器或模型服务。仅扫描本次提交新增内容，结果见 scan.txt。

## Risks And Follow-up

真实运管任务与新候选的现场核验分开统计。该测试不能证明现场执行已完成。

Refs: #117, #199
