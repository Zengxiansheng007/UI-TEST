# CR-20261229-331 - 核对历史前缀并撤回失证的补核状态

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.4 第 258、304、306 行，#197、#198、#199 复审 |
| Baseline | 7ec67328faf55bf1e26b0ea88e4e4154c827c428 |
| Author | Codex |
| Related Records | CR-20261229-332，CR-20261229-321，CR-20261229-322 |

## Summary

从首个绑定后继重读连续历史段，按仍有原件的补核关联显示当前写入状态。

## Context And Problem

报告只接受一段无绑定历史，补核失证后仍显示已受理。 旧创建与取消两段都缺少候选标记时，第二段没有任务进度可供直接读取。D04 编辑写入的原判未知，依赖 D08 只读补核才能标为已受理。只更新已核清单会令正文和有效写入矛盾。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/task_edition.py | 任务视图 | 检查原始前缀并隔离失证段，重算已核与写入状态，保留原判和次数。 |

## Decision And Alternatives

复用 prior_segment 对原始计划、派发引用、封存与原件的核验，比较首个有绑定后继引用的完整历史前缀。缺证或超时仍保留历史和限制，不给历史段补候选身份。沿用原报告与登记共用的 task_edition。

## Detailed Change

局部缺件按仍有证据的步骤重算，补核缺任一端时按运行号、步骤、写入编号取回原写入并列出未知限制。无关缺件仍保留可核补读和独立裁决。旧短记录恢复时无法核实的取消凭据不得证明未派发。

## Impact Analysis

原报告、观察和原判保留。重建、刷新和查询使用同一有效视图，不改变写入许可、取消规则、次数或调度。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | pytest 受控创建、取消与 D04 编辑续验 | 超时外泄及失证仍已受理复现。补正合成后继任务标识后单独复现两段误报 | Pfx7/r.log、Pfx7/r2.log |
| 定向 | 双段、校验超时、D04/D08 两端及 D07 对照 | 初次修复 4 项通过 | Pfx7/g.log |
| 回归 | pytest 旧记录与续验、索引、部分缺证和失败裁决 | 22 项通过，两项历史链核验受前一用例临时替身影响 | Pfx7/reg.log |
| 隔离 | 首次导入时记录核验函数身份，再按原顺序复查历史段及旧版 Chrome 三段 | 确认判定器缓存替身，测试先加载真实报告包。复查结果见日志 | Pfx7/ord.log、Pfx7/ok.log |
| 包检查 | validate_create_skill.py 普通与 --require-change-records | 见两项日志 | Pfx7/execution-report-base.log、Pfx7/execution-report-records.log |

## Safety And Privacy

仅本机合成和受控原件，校验超时使用替身。新增行敏感内容检查见 Pfx7/scan.log。未调用真实业务、外部模型或远端。

## Risks And Follow-up

历史段无候选身份，不能计入独立覆盖。任务身份或整条来源不可核时保守列出历史和限制。未进行真实页面、宿主安装或 PR 验收。
