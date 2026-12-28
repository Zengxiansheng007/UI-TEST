# CR-20261229-322 - 覆盖续验裁决与原件缺失并存的回归

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | validation |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.4 第 232、306 行，#198 第四项及 #199 复审 |
| Baseline | 3c04757f5e6415c6000e63a49a35f631efb5516e |
| Author | Codex |
| Related Records | CR-20261229-321，CR-20261229-202 |

## Summary

覆盖续验裁决与原件缺失并存的回归。验证独立来源的失败和缺项能够同时呈现。

## Context And Problem

首段原判通过，随后获得有效失败裁决。中段或末段缺失步骤回执会提前退出整个报告核验，跳过首段裁决，任务误显示未判定且全部已核项消失。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/test_task_report.py | 续验与裁决 | 通过三段受控投影、真实裁决和报告重建，分别遮蔽首、中、尾段步骤原件，另测归属冲突、重开后缺件及原件恢复。逐次比较日常版、摘要、登记与封存原判。 |

## Decision And Alternatives

保留完整任务身份、封存和分段归属检查。只有同一任务、同一候选且原件仍可验证的判断才能计入已核。不可用原件不能推导通过，也不能将历史裁决直接作为当前有效判断。

## Detailed Change

通过三段受控投影、真实裁决和报告重建，分别遮蔽首、中、尾段步骤原件，另测归属冲突、重开后缺件及原件恢复。逐次比较日常版、摘要、登记与封存原判。 原判、尝试、写入次数不改写，缺件时禁用独立完成和单次连续完成标记。

## Impact Analysis

影响报告重建和登记只读查询使用的任务视图。外部效果归属检查仍要求全部来源。执行授权、写入、运行登记身份和原始裁决不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 初次环境 | pytest 默认临时目录 | 路径预算不足，改用短目录 | Ed3c/red.log |
| 基线 | test_prior_adverse_review_updates_tail_report_and_index | 3 个缺件反例失败，完整对照通过 | Ed3c/red2.log |
| 定向 | 逐段遮蔽步骤原件和恢复 | 通过 | Ed3c/green1.log |
| 回归 | pytest test_task_report.py、test_task_progress.py 和既有接续校验 | 见最终回归日志 | Ed3c/regression.log |
| 包校验 | validate_create_skill.py 普通和 --require-change-records | 见包检查日志 | Ed3c/ui-test-base.log、Ed3c/ui-test-records.log |

## Safety And Privacy

仅本机受控样本，不接触真实业务、外部模型或凭据。新增行敏感内容检查见 Ed3c/scan.log。

## Risks And Follow-up

任务本身的身份或谱系不可核时仍整体停用独立完成。只核本次影响范围，未运行真实项目、未验证实际 PR、未安装或发布。
