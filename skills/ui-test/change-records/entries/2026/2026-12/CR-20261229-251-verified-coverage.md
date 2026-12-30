# CR-20261229-251 - 按原始断言核算跨段编辑和旧版创建

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.4，#171、#198 集成复审 |
| Baseline | f6c7ec30a3b383a74269718355219cd084ccd4c0 |
| Author | Codex |
| Related Records | CR-20261229-252，CR-20261229-203 |

## Summary

按原始断言核算跨段编辑和旧版创建。任务已核清单与累计写入分别计算，原段的未知、缺口和失败按原件保留。

## Context And Problem

旧实现只更新累计写入，原编辑缺口永远无法关闭。Midscene 的单条创建原件即使已经复验，也会因缺候选绑定而丢失已用次数。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/task_progress.py | 跨段核实 | 按原断言重核编辑，复验并引用旧版创建 |
| tests/test_task_readback.py | 跨段核实 | 两路补查、缺证、冲突与旧创建回归 |

## Decision And Alternatives

复用原始动作、断言和业务判定。补查仅能解决已证明的写入效果缺口，无权代替原提示、首次返回或其他必验事实。

## Detailed Change

核对原对象及同一笔编辑的只读查回。在同候选下保留已证不符。历史创建按原封存、回执和对象记录，不据此授予新资格。

## Impact Analysis

补核不新增写入，也不返回额度。缺少原始依据时保留缺项。只读回查兼容旧格式，原有报告和封存不改写。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | test_task_readback.py | 三项失败已复现 | Ttrace2/red.log |
| 定向回归 | pytest 离线两路受控原件 | 见独立测试结果 | Ttrace2/green3.log |
| 入口 | 既有接续和封存对照 | 本机离线记录 | Ttrace2/replay.log |
| 包检查 | validate_create_skill.py --require-change-records | 见包校验结果 | Ttrace2/ui-test.log |

## Safety And Privacy

仅用本地受控数据，新增行检查敏感内容。无外部模型、真实业务操作、安装或远端发布。

## Risks And Follow-up

候选验证不代表真实业务验收。未绑定候选不能提升为同版独立完成。
