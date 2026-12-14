# CR-20261214-713 - 单列未归属的短暂提示原图

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets / safety-and-governance / scripts-and-validation / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T13 |
| Baseline | c20740f3c9d046051fd9b91dd2eb91a73ce5d8f8 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-713 |

## Summary

单列未归属的短暂提示原图

## Context And Problem

通用提示只留文字。它可能在正式回执到达或观察结束前消失，等待人工核图还可能错过下一条提示。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md、scripts/interactive.cjs、scripts/interactive_monitor.cjs、scripts/ui_test_core/interactive_projection.py、tests/interactive.test.cjs、tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | T13 | 单列未归属的短暂提示原图 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

写入返回后在原观察区间内另拍一张未归属消息或提示。取图与目检分开，记录动作、时点及可见事件。单列补充图，不据此认定受理或替代正式回执和稳定结果。共用监测与离线复核保留旧记录。

## Impact Analysis

通用提示只留文字。它可能在正式回执到达或观察结束前消失，等待人工核图还可能错过下一条提示。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地隔离测试对照旧版本漏图与修复后同页补图，覆盖随后明确回执、仅有通用提示、确认框和旧版回执。见 T13 复审的 red-flash-baseline、green-flash2、components 和双路线回归记录。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T13 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T13 验证记录。

## Risks And Follow-up

只验证观察器和报告。合成事件不证明实际项目成功。历史时点缺图不补造。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T13
