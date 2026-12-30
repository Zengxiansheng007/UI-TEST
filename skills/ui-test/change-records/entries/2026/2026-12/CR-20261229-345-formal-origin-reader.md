# CR-20261229-345 - 恢复正式交付时对启动来源的离线读取

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.4，#200 T60 AC5、AC6 |
| Baseline | 67922a910d85204c2b7311bdb853120500747af8 |
| Author | Codex |
| Related Records | CR-20261229-291，CR-20261229-292 |

## Summary

恢复旧用例从主入口交付正式报告和登记时对原始启动来源的读取。

## Context And Problem

2f1ea39f 移除派发控制器导入时，已切换报告登记、观察和摘要的读取，遗漏了 recorded_origin 中的 read(start)。存在启动记录时抛出 NameError。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/stage_origin.py | recorded_origin | 在原路径校验后按 UTF-8 解析启动记录。 |
| tests/test_stage_origins.py | 启动来源 | 覆盖缺记录、旧记录缺来源、来源匹配、身份冲突和损坏 JSON。 |

## Decision And Alternatives

复用同文件的标准库读取方式。重新导入派发控制器会破坏仅安装主入口与报告包时的离线能力。

## Detailed Change

阶段和运行号均匹配才返回记录中的来源。原本缺记录或缺来源时仍返回 unknown，解析失败和身份冲突继续报错。

## Impact Analysis

单会话、整批正式交付及登记调用同一函数。无新增执行入口，授权、原件校验、未知写入防重和原始失败保持原样。

## Validation Evidence

本机 checks/T60/hostfix 保存以下记录，原故障见 checks/T60/host/test_selected_workflow.py.log。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 回归 | pytest test_stage_origins.py、test_dual_exploration_catalog.py | 新例修前复现 NameError，修后 4 项通过 | red.log、green.log |
| 原入口 | pytest test_selected_workflow.py | 未授权、核验失败、正式报告交付及幂等回查通过 | test_selected_workflow.py.log |
| 精简套件 | pytest test_batch_reader.py | 检查独立会话、批次及被改会话拒绝 | offline.log |
| 包校验 | validate_create_skill.py 普通和 --require-change-records | 见两次校验日志 | base.log、records.log |

## Safety And Privacy

仅使用离线合成输入。新增行敏感项扫描见 scan.log。未运行真实业务、调用外部模型或改动全局套件。

## Risks And Follow-up

本次聚焦宿主兼容缺陷。完整隔离清单和整票合验由集成任务统一执行。

Refs: #200。
