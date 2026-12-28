# CR-20261229-311 - 从双件封存恢复交互交付

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance |
| Source | #117 v1.4 第 259、302、306 行，#199 局部恢复复核 |
| Baseline | 3c04757f5e6415c6000e63a49a35f631efb5516e |
| Author | Codex |
| Related Records | CR-20261229-271 |

## Summary

交互式探索已有可复验的观察原件与对应路线的封存摘要时，允许从原运行补交报告或补登记。

## Context And Problem

登记失败时可能尚无 stage.json。原入口对已封存的运行仍要求当前候选与原候选相同，安装升级会造成补登失败。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_publish.py | finish、seal、projection_stamp | 按路线取摘要，区分首次封存和复验交付 |
| tests/test_task_progress.py | 候选变化后的登记中断 | 验证原件保留和损坏拒绝 |

## Decision And Alternatives

minimal-change。复用原交互入口逐件核验。Chrome 单独发布器需要另一类回执，Midscene 的归档命令直接读取观察，不替代交互来源核对。

## Detailed Change

只有观察与摘要都存在时才进入只读封存校验。根据原计划、授权、任务绑定和回执复核完整投影，摘要和观察均一致才按归档模式交付。缺任一件仍须通过首次判定的两次候选核对。无效原件不会自动重建。

## Impact Analysis

保持历史段的原始候选、业务判断与写入记录。来源冲突、核验规则导致投影不同时停止。已登记入口和业务派发逻辑不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | 合成登记故障及候选升级 | 可复现 E_INTERACTIVE_TASK_CANDIDATE | Seal3c/red.log、Seal3c/test-red.log |
| 局部回归 | pytest tests/test_task_progress.py 选取候选切换及登记恢复 | 首次回归 9 项通过，1 项发现已有页面的同名冲突。CR-20261229-312 修复后补登与异文冲突两项通过 | Seal3c/test-green.log、Seal3c/test-retry.log |
| 包校验 | validate_create_skill.py 普通及 --require-change-records | 结果见原始记录 | Seal3c/base.log、Seal3c/records.log |

## Safety And Privacy

仅隔离本地合成材料，无客户数据、模型调用、现场派发或全局安装。新增内容敏感信息检查见 Seal3c/scan.log。

## Risks And Follow-up

仅覆盖封存交付恢复。整套集成、现场和发布由上级任务分别核对。
