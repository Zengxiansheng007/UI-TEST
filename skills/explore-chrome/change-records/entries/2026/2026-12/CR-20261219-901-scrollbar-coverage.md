# CR-20261219-901 - 取图时出现纵向滚动条的整页校验

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 现场发现与合成回归 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a |
| Author | Codex |
| Related Records | CR-20261215-717 |

## Summary

在取图期间由短页切换到有纵向滚动条的长页时，验证实际内容区及完整高度，保留原图和前后尺寸。

## Context And Problem

原流程复测页面后仅校验文档来源。以取图前的尺寸检查可能拒绝新整页，也可能放过过短的旧视口画面。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/page_evidence.cjs | savePage, coverage | 确认同页布局变化，保存前后尺寸并复用原图核验 |
| tests/scrollbar_capture.test.cjs | 取图、现场检查与原件复读 | 合成正常、异常和缩放场景 |

## Decision And Alternatives

沿用原有两次测量与像素判据，不增加容差，不裁图、拼图或重复操作。滚动条实际宽度从内容区取得。

## Detailed Change

当 timeOrigin、视口和缩放保持一致，取图前内容恰好占满视口，取图后仅纵向溢出且内容区确实变窄时，按新宽及增长后的高度检查 PNG。保留 document_extent 并写入 document_extent_after，回执与步骤均可复读。其余情况沿用原判据。

## Impact Analysis

两种探索路线共用该入口。已有执行证据保持原样。现场检查、提交次数、权限和原图保存规则不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原因复现 | 旧版本的合成回执和视口图 | 复现误拒与误收 | shot9/isolated-5eaaiO/result.log |
| 定向用例 | node --test --test-isolation=none tests/scrollbar_capture.test.cjs tests/page_faults.test.cjs | 6 组通过 | shot9/isolated-2ZHopw/result.log |
| 扩展回归 | 原图、故障、现场审核、重访 | 见本次本地结果 | shot9/capture-regression.log |
| 交付检查 | 合成样本的原始回执、交付与篡改拒绝 | 见本次本地结果 | shot9/delivery.log |
| 包与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见本次本地结果 | shot9/validation.log |

## Safety And Privacy

仅使用合成图和模拟页面，无站点访问或模型调用。变更敏感数据扫描见本次本地 validation.log。

## Risks And Follow-up

未用于现场重新提交或追认旧证据。真实页面过渡、业务目标和现场可读性需在另行授权的运行中复核。未申请独立宿主提升或安装。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117
