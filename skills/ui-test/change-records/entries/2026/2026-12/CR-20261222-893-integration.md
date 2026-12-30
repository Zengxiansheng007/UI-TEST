# CR-20261222-893 - 统一两路原生比较及回执复核

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 v1.3 两路按同一判据复核 |
| Baseline | 70f84da |
| Author | Codex |

## Summary

统一两路原生比较及回执复核

## Context And Problem

同一包含条件在不可比类型上可能抛错或被忽略。列表排序可能错误使用字符串顺序，嵌套布尔可能被当作数字。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/observer/result_comparison.cjs, scripts/ui_test_core/case_results.py, scripts/ui_test_core/native_results.py, tests/test_result_comparison.py | 探索交付 | 统一两路原生比较及回执复核 |

## Decision And Alternatives

复用现有套件的观察模块，避免两条路线依赖对方安装。Python 对原始证据另行复核。

## Detailed Change

两条路线通过套件内观察模块比较同一类型的读值。按原判据分别处理相等、成员、上下界。嵌套布尔与数字混比保留未判定，回执不可比时报告步骤错误。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test 两包原生检查 32 项、pytest 比较及回执回归 93 项通过，受控输入 2704 组对照无 JS 与主仓 Python 差异 | 见本地候选检查记录 | 受控样本见 checks/compare 的 green-node.log、green-python-2.log、matrix.log，仅用于离线验证 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。新增内容按敏感字段规则检查。

## Risks And Follow-up

本轮只做离线对照，未调用真实浏览器和模型。JSON 数字经 JS 解析后不能还原 2.0 与 2 的原始写法。

Refs: #117
