# CR-20261223-677 - 优先执行本次限制并保留原问题的答复

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, references-and-assets |
| Source | #169 复审，联合规格 v1.3 第 125 至 147 行、N24 至 N30 |
| Baseline | b051684bc4934a7980431829169419159e337c0d |
| Author | Codex |
| Related Records | CR-20261223-675, CR-20261223-676 |

## Summary

两个入口都以本次决定为准。保留本次更严的上限，其他任务不能代答。

## Context And Problem

直接改组只读取长期上限，导致本次 0 次恢复为 10 次。首次判定先用当前精确匹配，覆盖了原题的缺项。未附答复重开会把拒绝改成等待。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/project_consent.cjs | change、grant | 直接替换、派生和匹配现有组合共用更严限制 |
| scripts/first_consent.cjs | checkConsent、assertCurrent | 按任务计划和步骤核对答复、未答项、授权编号与撤销 |
| references/first-consent.md | 项目许可 | 说明重开、改组和跨任务规则 |
| tests/p1_consistency.test.cjs | G005、N30 | 首次与 P1 离线验证 |

## Decision And Alternatives

保留长期许可，单独记录更严的任务上限。未答时按原题复核对照。已经答复并获准的步骤按有效编号复核，不能仅凭组合值相同继续。

## Detailed Change

任务日志用原题摘要定位答复。已有旧日志按答复引用、指令与步骤组合比对，拒绝时不新建许可。部分答复只复用已获准的独立部分。拒绝、未答和超时均停止派发。已撤销组合在原题保持撤销，新任务可用独立许可。

## Impact Analysis

主流程和独立阶段共用判定。P1 自身已有问题绑定和交接记录，核验其在独立阶段的复查。Chrome、正式执行和历史记录保持不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 修复前 | 独立脚本和定向测试 | 7 组有 6 组失败，补查撤销后复用与拒绝出口 | checks/169/priority/red/results.json、red-replace.log、red-answer.log、red-revoke.log |
| 原题和改组 | node --test --test-concurrency=1 | 离线定向 50 项通过，补充 4 项通过 | checks/169/priority/green-answer.log、native.log |

| 最终回归 | node --test --test-concurrency=1，筛选 N30、G005、P1 delta、P1 added field、added fields、native | 55 项通过 | checks/169/priority/green-final.log |
| 独立对照 | verify-decisions-169.cjs | 7 组通过 | checks/169/priority/final/results.json |
| 主流程和独立入口 | pytest test_first_consent.py 定向补充 | 7 项通过，执行跨越撤销补充修复，最终撤销检查见 Node 回归 | checks/169/priority/workflow.log |
| 记录与增量 | validate_create_skill.py --require-change-records、分类行计数、增量敏感模式扫描 | 本地候选通过，新增行无命中 | checks/169/priority/validated.log、scan.log |

## Safety And Privacy

本机合成测试及本机回环接收端。未操作真实页面或真实模型，未改全局安装。

## Risks And Follow-up

不覆盖真实模型、宿主独立强制或外部操作。原始用户消息及本机日志的可信性仍由调用方核实。

Refs: #117, #169
