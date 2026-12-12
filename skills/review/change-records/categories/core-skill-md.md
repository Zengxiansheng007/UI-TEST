# core-skill-md

## Purpose

Record changes to core-skill-md.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-409 | core-skill-md | changed | 按复核意图选择异常分支，保留失败归因和 P1 独立入口。 | applied |
| 2026-12-12 | CR-20261212-102 | 含未启动例的失败复核 | fixed | 复核沿用证据核查，不能以无依据的受阻行代替实际尝试。 | applied |

- CR-20261207-103 · P1 case revision and user decisions

## Detailed Records

### CR-20261213-409 - 按批次复核 Chrome 待确认异常

- Section changed: core-skill-md
- Before: 失败归因会略过业务成功的步骤，不能集中查看额外异常。
- After: 按复核意图选择异常分支，保留失败归因和 P1 独立入口。
- Why: UI-TEST #114 T09
- Impact: 只读异常复核与下游成员范围。
- Validation: 真实 Chrome 原件离线查回和隔离样本测试。
- Detail record: [变更与核验](../entries/2026/2026-12/CR-20261213-409-anomaly-groups.md)

### CR-20261212-102 - 含未启动例的失败复核

- Section changed: core-skill-md
- Before: 一条例外会使同批失败无法复核。
- After: 原件与索引走同一证据核对。旧索引仍逐字段比对原件摘要及全部原步骤。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

- [CR-20261207-103](../entries/2026/2026-12/CR-20261207-103-web-exploration.md) · Use the selected P1 handoff and actual step evidence to revise wording, order or references. Keep conflicting expectations and unverified points visible. Record each reply and execute only an approved point.
