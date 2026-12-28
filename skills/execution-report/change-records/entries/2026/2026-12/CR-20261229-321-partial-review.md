# CR-20261229-321 - 续验报告保留独立可核的生效裁决

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.4 第 232、306 行，#198 第四项及 #199 复审 |
| Baseline | 3c04757f5e6415c6000e63a49a35f631efb5516e |
| Author | Codex |
| Related Records | CR-20261229-322，CR-20261229-202 |

## Summary

续验报告保留独立可核的生效裁决。验证独立来源的失败和缺项能够同时呈现。

## Context And Problem

首段原判通过，随后获得有效失败裁决。中段或末段缺失步骤回执会提前退出整个报告核验，跳过首段裁决，任务误显示未判定且全部已核项消失。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/task_edition.py | 续验与裁决 | 分段验证封存、前缀、归属和原件。单步原件损坏按其摘要和文件归属隔离，无法定位或身份冲突时整段排除。按保留下来的尝试重算已核项，补读须同时保有两端。 |

## Decision And Alternatives

保留完整任务身份、封存和分段归属检查。只有同一任务、同一候选且原件仍可验证的判断才能计入已核。不可用原件不能推导通过，也不能将历史裁决直接作为当前有效判断。

## Detailed Change

分段验证封存、前缀、归属和原件。单步原件损坏按其摘要和文件归属隔离，无法定位或身份冲突时整段排除。按保留下来的尝试重算已核项，补读须同时保有两端。 原判、尝试、写入次数不改写，缺件时禁用独立完成和单次连续完成标记。

## Impact Analysis

影响报告重建和登记只读查询使用的任务视图。外部效果归属检查仍要求全部来源。执行授权、写入、运行登记身份和原始裁决不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 初次环境 | pytest 默认临时目录 | 路径预算不足，改用短目录 | Ed3c/red.log |
| 基线 | test_prior_adverse_review_updates_tail_report_and_index | 3 个缺件反例失败，完整对照通过 | Ed3c/red2.log |
| 定向 | 逐段遮蔽步骤原件和恢复 | 通过 | Ed3c/green1.log |
| 回归 | pytest test_task_report.py、test_task_progress.py 和既有接续校验 | 见最终回归日志 | Ed3c/regression.log |
| 包校验 | validate_create_skill.py 普通和 --require-change-records | 见包检查日志 | Ed3c/execution-report-base.log、Ed3c/execution-report-records.log |

## Safety And Privacy

仅本机受控样本，不接触真实业务、外部模型或凭据。新增行敏感内容检查见 Ed3c/scan.log。

## Risks And Follow-up

任务本身的身份或谱系不可核时仍整体停用独立完成。只核本次影响范围，未运行真实项目、未验证实际 PR、未安装或发布。
