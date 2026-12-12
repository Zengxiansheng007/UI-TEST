# safety-and-governance Change Ledger

## Purpose

记录 run-catalog 的安全与治理变更。

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-413 | safety-and-governance | changed | 按项目、模块与待审状态查回本批 | validated |

## Detailed Records

### CR-20261213-413 - 按项目、模块与待审状态查回本批

- Section changed: safety-and-governance
- Before: 项目查询缺少异常复核版本，重发或登记中断可能留下旧统计。
- After: 在内存或项目 SQLite 中从原件与历次答复重建 stage_reviews。保留原尝试状态并返回有效统计与同步缺口。
- Why: UI-TEST #114 T13，N11、N12、N14、N17。
- Impact: 同一阶段的日常正文、跨模块入口和登记。原始判定与导出保留当时版本。
- Validation: 本机 T13 隔离副本、SQLite 和离线回归，见详情。
- Detail record: [CR-20261213-413](../entries/2026/2026-12/CR-20261213-413-review-catalog.md)
