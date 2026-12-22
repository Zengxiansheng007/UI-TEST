# CR-20261222-886 - 核对逐例交接并封存未派发的依赖阻塞

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 第 111、187 行，#160 与 #162 批次复审 |
| Baseline | 70f84da |
| Author | Codex |

## Summary

核对逐例交接并封存未派发的依赖阻塞

## Context And Problem

首例 Codex 原生断言通过后，依赖项仅识别 Playwright 回读，导致第二例抛出 E_CHROME_CASE_DEPENDENCY，批次回执缺失。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/chrome_batch.cjs, tests/chrome_batch.test.cjs | 探索交付 | 核对逐例交接并封存未派发的依赖阻塞 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

按批保存逐例交接摘要，在明确尚未派发的前置拒绝时交付未执行项与批次回执。不把中断恢复或已派发异常伪装成未执行。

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
