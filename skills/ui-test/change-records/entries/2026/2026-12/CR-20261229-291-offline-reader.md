# CR-20261229-291 - 离线读取不预加载派发控制器

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.4，#199 离线回归 |
| Baseline | dbedad81ead9fcee6b0ca286ee549014848bf28b |
| Author | Codex |
| Related Records | CR-20261229-292，CR-20261127-079 |

## Summary

离线读取不预加载派发控制器。安装主入口和独立报告包即可回读已封存材料。

## Context And Problem

只读报告复用交互核验、摘要和报告来源逻辑。此前导入模块就加载派发控制器，精简套件在核对第一份会话前因缺 playwright-run 停止。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/workflow.py | 离线读取 | 主流程及正式阶段开始时加载发布能力 |
| scripts/ui_test_core/interactive_flow.py | 离线读取 | 进入交互执行再加载发布能力 |
| scripts/ui_test_core/stage_origin.py | 离线读取 | 按原 UTF-8 JSON 规则读取登记和来源 |

## Decision And Alternatives

沿用现有模块边界，按实际执行入口加载发布能力，沿用原 UTF-8 JSON 解析规则。保留精简套件测试隔离，无需补装执行器或忽略缺件错误。

## Detailed Change

三处执行函数入口先解析发布能力。原件读取仍校验阶段和报告归属。受控批次另取第一份会话核对单独交付，读取失败时在断言中保留子进程错误。

## Impact Analysis

报告读取仍逐份校验原件，未提供执行能力时不能开始执行。历史报告、脚本、用户安装及已登记证据不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | test_batch_reader_requires_all_original_sessions | 复现缺失派发能力 | T59batch/child-red2.log、T59batch/trace.log |
| 离线 | test_batch_reader.py 和 test_selected_suite.py | 4 项通过 | T59batch/green1.log |
| 入口 | 精简套件拒绝执行及阶段身份不符 | 阶段身份及三处执行入口全部通过 | T59batch/probe.log |
| 溯源 | test_stage_origins.py 与交互越界反例 | 11 项通过 | T59batch/origins.log |
| 包检查 | validate_create_skill.py 普通及 --require-change-records | 见包校验结果 | T59batch/ui-test-base.log、T59batch/ui-test.log |

## Safety And Privacy

本地受控数据，新增行检查敏感内容。无外部模型、真实业务、全局变更或发布。

## Risks And Follow-up

仅定向离线验证，整套集成检查由主任务另行核对。
