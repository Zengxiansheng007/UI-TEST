# CR-20261228-999 - 从分段登记核对任务判断

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | run-catalog |
| Change Type | changed |
| Scope | scripts-and-validation / downstream-and-handoff / core-skill-md |
| Source | UI-TEST #117 v1.4，#198 T58，H21、W033、W034 |
| Baseline | e2cf2e4cd12ec1b1fde66859092c9a3639ac9221 |
| Author | Codex |
| Related Records | ui-test CR-20261228-997 |

## Summary

项目目录及按运行、用例或分支查回的登记从同一批原件计算任务判断，保留原段独立身份。

## Context And Problem

运行、用例与历史查询缺少分段任务的覆盖和累计写入。

## Sections Changed

scripts/assessments.py 查回当时任务与当前有效业务结论。scripts/catalog_html.py 和 scripts/lookup.py 复用同一投影。只读查询不往 SQLite 写业务原值。

## Decision And Alternatives

保持一次运行一份日常报告。复用封存的分段原判、有效四项结论和同任务写入归属，索引刷新和显式导出不启动新运行。

## Detailed Change

先核任务、原段、计划与实际执行者，再按业务步骤核实读值。补读和多个断言共用原步骤，新增写入按原始效果记录。缺失读值不能由不同尝试的图片替代。

## Impact Analysis

可重建副本使用复制后的相对引用，业务恢复校验保持原有工作区要求。旧版无分段材料时保留原交付。

## Validation Evidence

- 两路合成代办、迁移、两次刷新与导出见本机 checks/T58/green1.txt。补读正反例见 limited-green1.txt。保留 red.txt、limited-red.txt 和 gap-red.txt。
- 从既有隔离两段副本返回原步骤及原生依据，损坏首段单项读值后保留后段编辑和两次写入。见 split-green1.txt 和 gap-green1.txt。
- 候选包结构与变更记录校验见本机 checks/T58/run-catalog-skill.txt。独立运行核对见 checks/T58/runtime/result.json。

## Safety And Privacy

本票仅验证已封存的隔离副本和合成回执。增量敏感项检查见 checks/T58/scan.txt。无新页面操作、模型请求、安装或真实项目变更。

## Risks And Follow-up

旧报告未包含的任务资料需要回到有完整原件的项目查回。真实浏览器双路线资料的最终联合验收由 #199 另核。
