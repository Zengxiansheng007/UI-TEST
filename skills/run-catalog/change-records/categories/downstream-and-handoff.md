# downstream-and-handoff Change Ledger

## Purpose

记录 run-catalog 的 downstream-and-handoff 变更。

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-102 | 多例计划登记与缺证定位 | fixed | 查询沿用证据核查，损坏的受阻记录必须列为缺证。 | applied |

## Detailed Records

### CR-20261212-102 - 多例计划登记与缺证定位

- Section changed: downstream-and-handoff
- Before: 登记查回只查顶层计划身份，多例误报缺少执行版本。
- After: 在已核对摘要的批准清单逐例匹配，保留实际派发数和原件位置，尝试损坏时列缺口。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)
