# CR-20261213-410 - 混批首版与原步骤

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation / downstream-and-handoff / core-skill-md / safety-and-governance |
| Source | UI-TEST #114 T10 |
| Baseline | edf7efe7c58bd8e9ba6a7f48e4fe19ff98df7253 |
| Author | Codex |
| Related Records | CR-20261213-411 |

## Summary

首次交付和复核共用原件判定。按用例与分支核对完整、中断、未启动和最终通过数，从待审组及各类问题进入对应尝试的原步骤。保留原始图片或缺图原因。

## Context And Problem

原首版仅列完整与通过数，批末存在写入未知时无法从交接看到其他待审组。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/observations.py、scripts/review_report.py、scripts/stage_report.py、tests/test_daily_chrome_groups.py、SKILL.md | Chrome 探索 | 混批首版与原步骤 |

## Decision And Alternatives

沿用现有复核分组、同一业务模块入口与原件。没有人工答复时不创建裁决登记。

## Detailed Change

首次交付和复核共用原件判定。按用例与分支核对完整、中断、未启动和最终通过数，从待审组及各类问题进入对应尝试的原步骤。保留原始图片或缺图原因。

## Impact Analysis

正式执行的准入保持原状。附注可以通过，未知写入仍停在原处。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 首版与历史 | pytest test_daily_chrome_groups.py、test_chrome_progress.py、test_chrome_batch.py | 通过 | 本机 T10 回归结果 |
| 包校验 | validate_create_skill.py skills/execution-report --require-change-records | 通过 | 本机 T10 验证记录 |

| 本机四例 | Chrome MCP 与同页 Playwright | 甲的发送已核实，原受理层未核实，修正误计后仅丙写入未知 | T10 ten1 的原始回执与隔离重发记录 |

## Safety And Privacy

已检查本次差异，未发现敏感数据。仅限隔离合成数据。复核和报告不派发浏览器动作。

## Risks And Follow-up

本地候选验证不涉及全局安装或真实客户业务。跨对话和 P1 完整联验由 T17 跟进。

Refs: UI-TEST #114 T10, N06, N08, N09, N11, N12, N13.
