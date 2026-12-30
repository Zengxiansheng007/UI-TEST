# CR-20261214-538 - 正式 Playwright 保留获准 POC 原图并隔离凭据

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | playwright-run |
| Change Type | changed |
| Scope | scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 T38 |
| Baseline | 0afd3504d6e16857b5280fbee3ac9b35a72d6d7b |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-538 |

## Summary

正式 Playwright 保留获准 POC 原图并隔离凭据

## Context And Problem

通用页面标记和项目遮罩会隐藏 POC 业务内容。原先也未区分凭据隔离是否已经核实。两个同优先级 pytest 收尾钩子可能在会话核实前就读取写入结果，已确认写入后的失败节点误报未知。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/codex_pytest_dispatch.py、scripts/pytest_runtime_plugin.py、tests/fixtures/budget_case.py、tests/test_formal_budget.py | T38 | 正式 Playwright 保留获准 POC 原图并隔离凭据 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

在 capture_step 复用已确认测试范围与原件策略，保留整页业务原值，只遮挡认证字段。错项目停止，隔离不明记录缺图，历史项目保持原行为。正式入口仍沿原节点许可和 V5 生成。由会话控制器在核实事务及封存后统一发布写入结果。无回执或写入未知继续暂停。

## Impact Analysis

通用页面标记和项目遮罩会隐藏 POC 业务内容。原先也未区分凭据隔离是否已经核实。两个同优先级 pytest 收尾钩子可能在会话核实前就读取写入结果，已确认写入后的失败节点误报未知。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | T38 本地验收和 test_formal_originals.py，另核对临时合成页、V5、日常及单文件离线图文。test_formal_budget.py 对照已核实写入与未知结果。 |
| 结构与记录 | validate_create_skill.py skills/playwright-run --require-change-records | 见分票验收 | T38 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T38 验证记录。

## Risks And Follow-up

仅隔离正式测试，不涉及真实项目、模型或全局安装。认证区域由项目运行时核实。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 T38
