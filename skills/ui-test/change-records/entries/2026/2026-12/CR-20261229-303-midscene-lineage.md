# CR-20261229-303 - 按取消凭据核算一次履行并恢复旧创建链

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.4 W033、H21，#199 复核 |
| Baseline | 3c04757f5e6415c6000e63a49a35f631efb5516e |
| Author | Codex |
| Related Records | CR-20261229-304，CR-20261229-251 |

## Summary

按取消凭据核算一次履行并恢复旧创建链。

## Context And Problem

旧段定位取消记为未知，原占用履行会与它重复计数。早期短记录还会漏掉第一段创建。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/task_progress.py | Midscene 接续 | 核对同一任务、原始引用和占用，保留原段未知，只计经台账复验的后段履行。回读早期短记录时逐段查回已用次数和原凭据。 |
| tests/test_task_readback.py | 受控原件 | 核对成功、冲突和原件缺失。 |

## Decision And Alternatives

直接重用原取消和履行校验，避免按停点或标题推测。每个历史段保留自己的执行者和原判。

## Detailed Change

核对同一任务、原始引用和占用，保留原段未知，只计经台账复验的后段履行。回读早期短记录时逐段查回已用次数和原凭据。

## Impact Analysis

保留防重和原件校验。未绑定候选的来源只保留凭据和已用次数，不能用于独立验收。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | 离线定向回归 | 已复现失败 | Lin3c/red-python.log、Lin3c/red-js.log |
| 只读核对 | node --test 定位取消与履行 | 两项通过 | Lin3c/green-js.log |
| 分段核算 | pytest test_task_readback.py | 见本机记录 | Lin3c/green.log |
| 包校验 | validate_create_skill.py --require-change-records | 见本机记录 | Lin3c/ui-test-records.log |

## Safety And Privacy

隔离合成数据，未发起浏览器、业务、外部模型或远端操作。新增内容扫描见 Lin3c/scan.log。

## Risks And Follow-up

仅验证候选本地行为，未安装，未作真实项目验证。旧段没有候选标记时不推断其版本。
