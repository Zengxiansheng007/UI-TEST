# CR-20261213-515 - 在执行方只读重访稳定结果并独立统计整页缺口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T15 |
| Baseline | c7246645e38ad75c8ef6ed31cd74e08a29b7ca15 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-515 |

## Summary

在执行方只读重访稳定结果并独立统计整页缺口

## Context And Problem

离页前可保留稳定状态，但无法关联新图，唯一必验整页缺失时可能误计通过。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md、scripts/chrome_pages.cjs、scripts/chrome_step.cjs、scripts/monitoring.py、scripts/onsite.cjs、scripts/revisit.cjs、scripts/revisit_source.py、tests/revisit.test.cjs、tests/test_original_page.py | T15 | 在执行方只读重访稳定结果并独立统计整页缺口 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

在原许可下分路线验证标准来源、原页面、对象、版本与稳定结果，采集时重新核对，回执只追加。报告读取补拍原件，保留原缺口并分开列出业务和页面质量。

## Impact Analysis

离页前可保留稳定状态，但无法关联新图，唯一必验整页缺失时可能误计通过。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | revisit.test.cjs、test_original_page.py、test_revisit.py 和本机隔离演练见 T15 验收。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T15 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T15 验证记录。

## Risks And Follow-up

本机候选。宿主负责核准当前身份、只读重访许可和实际画面。未执行外部模型或全局安装。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T15
