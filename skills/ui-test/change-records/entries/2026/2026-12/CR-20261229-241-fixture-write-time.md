# CR-20261229-241 - 按 MCP 回执核对合成删除时间并登记跨段回归

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | #117 v1.4 离线集成验收 |
| Baseline | f6c7ec30a3b383a74269718355219cd084ccd4c0 |
| Author | Codex |
| Related Records | CR-20261229-221、CR-20261229-203 |

## Summary

修正合成 C03 的提交时间并补齐两路任务查回的离线登记。

## Context And Problem

首次合并验证在 C03 停止。外层动作开始比工具回执早 1 毫秒。夹具取前者，执行器按后者验证提交时间，导致仅在同毫秒启动时通过。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/interactive_non_dispatch.cjs | 合成 C03 | 在工具回执前引入异步间隔，从同一次 MCP 回执读取提交时间 |
| tests/test_chrome_edit_resume.py | 接续删除 | 断言外层开始早于提交且提交时间等于工具回执 |
| 仓库 tests/isolated.json | report | 登记 test_task_readback.py |

## Decision And Alternatives

沿用回执原件和既有时间判据。无需容差或重试。

## Detailed Change

延时限于编辑接续样本的 C03 点击。验证从最终保存的动作、回执、待查回记录三方取值。新增测试文件在报告组各登记一次。

## Impact Analysis

仅改变合成测试和离线选择，保留既有写入保护、时间约束和原始失败证据。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | 定向 pytest | 115 通过，1 项 E_INTERACTIVE_WRITE_TIME | checks/Merge14d/python.log |
| 定向 | pytest test_chrome_edit_resume.py test_task_readback.py | 3 通过，合成提交与外层动作相差 8 毫秒 | checks/Merge14d/fixture.log、proof.log |
| 登记 | pytest tests/test_isolated_runner.py -k segment_checks_run_in_the_offline_suite 与逐文件计数 | 1 通过，新增两文件在 report 各出现一次 | checks/Merge14d/groups.log、proof.log |
| 候选 | validate_create_skill.py 普通及变更记录检查 | 结果见本地合并验证日志 | checks/Merge14d/fixture-normal.log、fixture-records.log |

## Safety And Privacy

仅离线合成数据，新增内容复核未见凭据、真实账号或客户材料。

## Risks And Follow-up

此次只复验失败项及直接关联的查回和登记。未进行全仓运行、真实页面、模型或正式业务测试。
