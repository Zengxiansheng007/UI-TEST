# core-skill-md Change Ledger

## Purpose

记录 evidence 的 core-skill-md 变更。

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-520 | core-skill-md | changed | 同一运行的日常重建、离线复核与原件查回 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-102 | 混批步骤证据与缺口 | fixed | 核查已绑定的步骤材料，缺少核对证据时指出原件内的具体缺口。 | applied |

## Detailed Records

### CR-20261214-520 - 同一运行的日常重建、离线复核与原件查回

- Section changed: core-skill-md
- Before: 补拍、历史摘要及搬移图片缺少同链接重建和单文件独立校验。
- After: 核对原运行、回执和原图。重建保留旧版及决定，预期修订单列。按同版复用业务意见，导出件独立核验。
- Why: Web 探索执行一致性与阶段报告 T20
- Impact: 既有运行原件保留。只在本地合成副本验证。真实审阅、授权和安装由宿主独立核实。
- Validation: test_report_lifecycle.py、test_portable_report.py；本机隔离样本核对历史摘要、补拍与负例。
- Detail record: [CR-20261214-520](../entries/2026/2026-12/CR-20261214-520-web-consistency.md)


### CR-20261212-102 - 混批步骤证据与缺口

- Section changed: core-skill-md
- Before: 交付与独立读取使用不同的空步骤规则。
- After: 核对实际步骤前缀和停点，未启动只给计划和原因指针，已尝试但损坏时返回原件缺口。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)
