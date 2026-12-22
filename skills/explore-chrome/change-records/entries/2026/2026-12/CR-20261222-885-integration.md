# CR-20261222-885 - 核验原生前例观察与结果原件

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 第 111、187 行，#160 与 #162 批次复审 |
| Baseline | 70f84da |
| Author | Codex |

## Summary

核验原生前例观察与结果原件

## Context And Problem

首例 Codex 原生断言通过后，依赖项仅识别 Playwright 回读，导致第二例抛出 E_CHROME_CASE_DEPENDENCY，批次回执缺失。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/chrome_step.cjs, scripts/step_actions.cjs | 探索交付 | 核验原生前例观察与结果原件 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

两入口沿用独占观察摘要，原生前例另核当次计划、页面、动作与新观察、逐项比较、原件及其所属对象。保留原 Playwright 交接与写入守卫。

## Impact Analysis

原生路线可在关闭 Playwright 辅助回读时接续。只有同批已验证的前置有效。直接调用仍拒绝不完整交接。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test --test-concurrency=1 运行 chrome_batch、semantic、step_actions、write_chain 四套测试以及 pytest 运行 test_chrome_batch.py、test_write_chain.py | Node 60/60，Python 26/28，P1 revoked 与 rollback 在 70f84da 基线和本次均返回 review 而非 explore，详见 baseline-python.log 与 diagnose.log，重建缺少 capture_gap_version、viewport_gap | checks/batch 下的 red1、red2、node-final、node-refactor 和 python-env 日志，限离线合成样本 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。新增内容敏感字段扫描 0 项命中，见 checks/batch/scan.log。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #160, #162
