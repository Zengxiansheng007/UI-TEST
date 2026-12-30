# CR-20261222-842 - 将必验时段纳入业务判定并展示交互提示

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 N02、N03、N04、N09 及 #161 |
| Baseline | 12c9b5a + efd51ed |
| Author | Codex |

## Summary

将必验时段纳入业务判定并展示交互提示

## Context And Problem

额外提示曾使正常成功也进入待复核。四项判定此前没有把原稿禁错与观察缺口纳入业务结论。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/four_results.py、process_check.py、coverage_view.py、tests/test_monitoring_outcomes.py | 探索交付 | 将必验时段纳入业务判定并展示交互提示 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

按同版原稿逐步核对禁错条件。保留已观察到的失败，再列缺口。辅助异常只进入复核。按框架展示网页提示、变化、消失和技术信号各自时段，引用和未执行不计新观察。

## Impact Analysis

仅 v1.3 改变业务判据，交互观察按事件单独复核。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | python -m pytest -q skills/execution-report/tests/test_monitoring_outcomes.py 和 test_four_results.py 以及交互首发 HTML 回归 | 阶段监听 18 项、报告与覆盖 46 项、交互和禁错 34 项、原生层合并回归 32 项、两路线各两种观察来源 4 项通过，部分重叠 | 受控样本。红绿日志位于隔离验证目录 checks/161，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。新增行敏感模式扫描零匹配。

## Risks And Follow-up

本地 Chromium 两路共用监听以受控页面驱动，未调用外部模型或真实业务。独立宿主晋级检查仍缺原包的 gate-contract.json。原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #161
