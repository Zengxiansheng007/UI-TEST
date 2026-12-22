# CR-20261222-841 - 独立核对每条反馈及其原稿要求

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 N02、N03、N04、N09 及 #161 |
| Baseline | 12c9b5a + efd51ed |
| Author | Codex |

## Summary

独立核对每条反馈及其原稿要求

## Context And Problem

额外提示曾使正常成功也进入待复核。四项判定此前没有把原稿禁错与观察缺口纳入业务结论。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/observer/feedback.py、monitoring.py、scripts/interactive_monitor.cjs、scripts/ui_test_core/interactive_projection.py 与 tests | 探索交付 | 独立核对每条反馈及其原稿要求 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

原稿 v1.3 决定禁错。计划与交互路径分别核对当前动作、对象、提示时序和本次断言，成功提示与额外错误、技术信号分别保留。未核实的拒绝和未确定的提示保留待查。明确指向其他写入的提示不能判当前对象禁错失败。

## Impact Analysis

仅 v1.3 改变业务判据，交互观察按事件单独复核。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test --test-concurrency=1 skills/ui-test/tests/feedback_outcomes.test.cjs 与 pytest skills/ui-test/tests/test_interactive_publish.py 的提示、拒绝和时段回归 | 阶段监听 18 项、报告与覆盖 46 项、交互和禁错 34 项、原生层合并回归 32 项、两路线各两种观察来源 4 项通过，部分重叠 | 受控样本。红绿日志位于隔离验证目录 checks/161，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。新增行敏感模式扫描零匹配。

## Risks And Follow-up

本地 Chromium 两路共用监听以受控页面驱动，未调用外部模型或真实业务。独立树旧版测试夹具仍指向旧路径，在隔离导出副本按 #159 的 c49f6ef 对齐一行路径后 32 项通过。独立宿主晋级检查仍缺原包的 gate-contract.json。原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #161
