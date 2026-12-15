# CR-20261213-514 - 保留采集故障并在离开唯一现场前复查整页

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T14 |
| Baseline | f9bf6a844c0f367e191e7ee1922889c59e84d161 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-514 |

## Summary

保留采集故障并在离开唯一现场前复查整页

## Context And Problem

提交前无效原图不会阻止操作，独立回读与补拍记录缺少现场处置依据。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md、scripts/chrome_pages.cjs、scripts/chrome_step.cjs、scripts/onsite.cjs、scripts/page_evidence.cjs、scripts/step_actions.cjs、tests/chain_sample.cjs、tests/onsite.test.cjs、tests/page_faults.test.cjs、tests/page_sample.cjs、tests/step_actions.test.cjs | T14 | 保留采集故障并在离开唯一现场前复查整页 |
| scripts/publish.py、scripts/monitoring.py、tests/test_linked.py、tests/attribution.cjs、tests/write_sample.cjs | T14 联验 | 把零派发的提交前暂停关联到同版步骤观察和原始截图请求。缺少步骤封存、尝试或请求不一致时拒绝仅凭说明登记。正常合成页补齐截图与复核能力，保留缺能力对照。语义回执测试使用独立观察窗，产品时限和短时限测试保持原值。 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

本机核对原图、对象和时点，故障及独立读值分开保存。只允许同页补拍，原许可下核实稳定详情后允许带缺口继续。报告呈现首次故障、修复与补拍，留存原结论。

本机浏览器首跑发现发布时把采集后形成的现场决定也拿去与先前写入的原图回执比较。publish.py 逐项核实原始回执，现场决定另归已经封存的步骤观察。后续新增的检查见 tests/test_onsite_receipt.py，覆盖原件不改、冲突及回执缺失。复用同批原件发布，不重跑操作。

把零派发的提交前暂停关联到同版步骤观察和原始截图请求。缺少步骤封存、尝试或请求不一致时拒绝仅凭说明登记。正常合成页补齐截图与复核能力，保留缺能力对照。语义回执测试使用独立观察窗，产品时限和短时限测试保持原值。

## Impact Analysis

提交前无效原图不会阻止操作，独立回读与补拍记录缺少现场处置依据。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | onsite.test.cjs、onsite_mid.test.cjs、test_page_evidence.py、恢复回归和隔离现场见 T14 验收。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T14 结构验证日志 |
| 联验 | test_linked.py、test_timeline.py、test_chrome_receipts.py | 通过 | 49 项本地隔离检查 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T14 验证记录。

## Risks And Follow-up

本机候选。执行方负责现场看图。原始证据不发布，实际模型与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T14
