# CR-20261228-995 - 在隔离副本复核分段写入归属

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation / downstream-and-handoff / references-and-assets |
| Source | UI-TEST #117 v1.4，#198 T58，H21、W033、W034 |
| Baseline | e2cf2e4cd12ec1b1fde66859092c9a3639ac9221 |
| Author | Codex |
| Related Records | ui-test CR-20261228-997 |

## Summary

复用原有对象、效果、回执与身份核对，只给报告读取已核副本的入口。执行时仍用原工作区重新核验。

## Context And Problem

重发时绝对路径已变，无法直接用执行器的原位置回放恢复代办归属。

## Sections Changed

scripts/ui_test_core/task_progress.py 允许只读投影提供已核材料读取器。tests/test_task_report.py 用真实工作流与离线替身复查两路搬移、重发、登记、历史和导出。

## Decision And Alternatives

保持一次运行一份日常报告。复用封存的分段原判、有效四项结论和同任务写入归属，索引刷新和显式导出不启动新运行。

## Detailed Change

先核任务、原段、计划与实际执行者，再按业务步骤核实读值。补读和多个断言共用原步骤，新增写入按原始效果记录。缺失读值不能由不同尝试的图片替代。

## Impact Analysis

可重建副本使用复制后的相对引用，业务恢复校验保持原有工作区要求。旧版无分段材料时保留原交付。

## Validation Evidence

- 两路合成代办、迁移、两次刷新与导出见本机 checks/T58/green1.txt。补读正反例见 limited-green1.txt。保留 red.txt、limited-red.txt 和 gap-red.txt。
- 从既有隔离两段副本返回原步骤及原生依据，损坏首段单项读值后保留后段编辑和两次写入。见 split-green1.txt 和 gap-green1.txt。
- 候选包结构与变更记录校验见本机 checks/T58/ui-test-skill.txt。独立运行核对见 checks/T58/runtime/result.json。

## Safety And Privacy

本票仅验证已封存的隔离副本和合成回执。增量敏感项检查见 checks/T58/scan.txt。无新页面操作、模型请求、安装或真实项目变更。

## Risks And Follow-up

旧报告未包含的任务资料需要回到有完整原件的项目查回。真实浏览器双路线资料的最终联合验收由 #199 另核。
