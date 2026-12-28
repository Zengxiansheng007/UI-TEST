# CR-20261229-344 - 保留取消台账替身的原始断言异常

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | validation |
| Scope | scripts-and-validation |
| Source | #199 测试夹具复审 |
| Baseline | 160d83a7904a2c1f4884c5081c6e9a0bcaef0991 |
| Author | Codex |
| Related Records | CR-20261229-343 |

## Summary

保留合成台账对照中命令不符时的原始断言和调用位置。

## Context And Problem

task_progress._fulfillment 仅捕获 subprocess.TimeoutExpired。测试替身只提供 run，断言失败后查找异常类型又产生 AttributeError，遮住真正的校验失败。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/test_native_interactive.py | synthetic_cancelled_history | 为模块替身保留标准库 TimeoutExpired 类型。 |

## Decision And Alternatives

沿用局部替身，不替换全局 subprocess.run，不修改生产异常处理。

## Detailed Change

直接引用原异常类。错误的校验器路径仍由 ledger 断言拒绝，传播原始异常。

## Impact Analysis

不改变写入次数、前段核验、迟到冲突或业务判定。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 错误命令 | 同一合成探针调用实际 _fulfillment | 基线 AttributeError 遮住 AssertionError，修后直接抛出原断言，核对异常类型身份 | Nwreg/diag/probe.py、red.log、green.log |
| 定向 | pytest 迟到冲突十个参数和单次履行超时对照 | 见运行日志及退出码 | Nwreg/diag/targeted.log、targeted.code |
| 登记 | validate_create_skill.py 普通与 --require-change-records | 见校验日志 | Nwreg/diag/base.log、records.log |

## Safety And Privacy

仅使用本地合成输入。新增行扫描见 Nwreg/diag/scan.log。无真实业务、网络、模型或安装。

## Risks And Follow-up

本次仅复核测试诊断和受影响场景，未运行全套隔离检查。

Refs: #199。
