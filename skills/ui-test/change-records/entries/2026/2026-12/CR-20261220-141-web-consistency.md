# CR-20261220-141 - 按自然响应核实写入并拒绝冲突结论

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261220-V12 T141 |
| Baseline | 3b91c4d + archived working tree eb963ccc8f70 |
| Author | Codex |
| Related Records | 同批各包 CR-20261220-141 |

## Summary

按自然响应核实写入并拒绝冲突结论

## Context And Problem

仅解析成功布尔值会漏掉业务码冲突，初步读值之后出现第二个候选请求也可能误判成功。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs、scripts/interactive.cjs、scripts/ui_test_core/interactive_projection.py、tests/interactive.test.cjs、tests/test_interactive_publish.py、references/interactive-exploration.md | T141 | 按自然响应核实写入并拒绝冲突结论 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

为需要严格判读的站点保留可选的原文内存回调。去除原文，只将固定分类交给结算和复查，歧义时停止依赖写入。沿用无新字段的历史交付范围。

## Impact Analysis

仅解析成功布尔值会漏掉业务码冲突，初步读值之后出现第二个候选请求也可能误判成功。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地样本：交互 28 项、自然回执 13 项、发布防误判 5 项。原版未能拒绝四种矛盾的发布输入。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T141 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T141 验证记录。

## Risks And Follow-up

隔离验证。实际项目执行、分发与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261220-V12 T141
