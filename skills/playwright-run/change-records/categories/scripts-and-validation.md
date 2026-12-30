# scripts-and-validation

## Purpose

Track changes to scripts-and-validation.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-538 | scripts-and-validation | changed | 正式 Playwright 保留获准 POC 原图并隔离凭据 | applied |


- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- [CR-20261127-076 · Formal write budget](../entries/2026/2026-11/CR-20261127-076-formal-budget.md)

## Detailed Records

### CR-20261214-538 - 正式 Playwright 保留获准 POC 原图并隔离凭据

- Section changed: scripts-and-validation
- Before: 通用页面标记和项目遮罩会隐藏 POC 业务内容。原先也未区分凭据隔离是否已经核实。两个同优先级 pytest 收尾钩子可能在会话核实前就读取写入结果，已确认写入后的失败节点误报未知。
- After: 在 capture_step 复用已确认测试范围与原件策略，保留整页业务原值，只遮挡认证字段。错项目停止，隔离不明记录缺图，历史项目保持原行为。正式入口仍沿原节点许可和 V5 生成。由会话控制器在核实事务及封存后统一发布写入结果。无回执或写入未知继续暂停。
- Why: Web 探索执行一致性与阶段报告 T38
- Impact: 既有运行原件保留。仅隔离正式测试，不涉及真实项目、模型或全局安装。认证区域由项目运行时核实。
- Validation: T38 本地验收和 test_formal_originals.py，另核对临时合成页、V5、日常及单文件离线图文。test_formal_budget.py 对照已核实写入与未知结果。
- Detail record: [CR-20261214-538](../entries/2026/2026-12/CR-20261214-538-web-consistency.md)


### CR-20261127-076 · Scoped formal write permits

The approved node and phase limit restricts protected writes before the click. See the [change and controlled regression evidence](../entries/2026/2026-11/CR-20261127-076-formal-budget.md).

The controller regression also reopens the failed batch, checks that no additional node ran, and reads the original denial from the formal report.

CR-20261127-076 also covers a denied reservation followed by an interrupted worker in the same serial report.

### CR-20261212-106 - Module reports

- Section changed: scripts-and-validation
- Before: Consumers assumed a stage-local report.html.
- After: Return the same stage URL for dispatch, interruption and standalone session delivery. Keep the interrupted batch and the unstarted rows together.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)
