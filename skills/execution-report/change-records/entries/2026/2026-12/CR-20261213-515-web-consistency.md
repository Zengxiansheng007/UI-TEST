# CR-20261213-515 - 在执行方只读重访稳定结果并独立统计整页缺口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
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
| SKILL.md、scripts/business_review.py、scripts/daily_images.py、scripts/observations.py、scripts/page_proof.py、scripts/review_report.py、scripts/revisit_evidence.py、scripts/stage_report.py、tests/test_revisit.py | T15 | 在执行方只读重访稳定结果并独立统计整页缺口 |
| scripts/appearance_review.py、scripts/review_repairs.py、references/appearance-review.md、references/business-review.md、tests/test_repair_review.py | T15 与 T18 | 关联历史请求和补图，单列无图与被拒实物 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

在原许可下分路线验证标准来源、原页面、对象、版本与稳定结果，采集时重新核对，回执只追加。报告读取补拍原件，保留原缺口并分开列出业务和页面质量。

同版复核用原请求和采集回执核对补拍。历史无图关系须单列，保留被拒原件和未补缺口。

极窄原图按实际尺寸核对采集故障，必须保留原件、审阅实见和对应补图，未看补图不可通过。

## Impact Analysis

离页前可保留稳定状态，但无法关联新图，唯一必验整页缺失时可能误计通过。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | revisit.test.cjs、test_original_page.py、test_revisit.py 和本机隔离演练见 T15 验收。 |
| 同版交接 | test_repair_review.py、test_appearance_review.py、test_business_review.py | 见交叉验收 | 受控意见仅用于验证契约 |
| 结构与记录 | validate_create_skill.py skills/execution-report --require-change-records | 见分票验收 | T15 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T15 验证记录。

## Risks And Follow-up

本机候选。宿主负责核准当前身份、只读重访许可和实际画面。未执行外部模型或全局安装。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T15
