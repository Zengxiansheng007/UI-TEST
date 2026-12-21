# CR-20261214-618 - 按已封存的初审版本核对格式复查

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T18 |
| Baseline | 995021c759d78a89b237e4941c0581435a4257f6 |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-618 |

## Summary

按已封存的初审版本核对格式复查

## Context And Problem

追加格式指导后，重新按最新提示计算旧任务会拒绝已封存且来源未变的初审。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/appearance_review.py、tests/test_appearance_review.py | T18 | 按已封存的初审版本核对格式复查 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

仅对已交回且摘要绑定的旧版 appearance-v2 核验已知说明摘要、完整任务及原意见。历史补图条件、交付来源和版本仍按原件重算。独立新副本沿用最新指导，不修改历史材料。

## Impact Analysis

追加格式指导后，重新按最新提示计算旧任务会拒绝已封存且来源未变的初审。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地 #117 集成复审 995021c7，格式、补图与双检回归 49 项。含正确、改字、未知、摘要冲突、事实变动和来源变动六例。见 report.log。 |
| 结构与记录 | validate_create_skill.py skills/execution-report --require-change-records | 见分票验收 | T18 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T18 验证记录。

## Risks And Follow-up

仅合成意见验证交接。独立看图由现场另行实施。不接纳未知旧说明。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T18
