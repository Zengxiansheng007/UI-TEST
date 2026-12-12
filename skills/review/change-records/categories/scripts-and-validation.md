# scripts-and-validation

## Purpose

Record changes to scripts-and-validation.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-102 | 含未启动例的失败复核 | fixed | 复核沿用证据核查，不能以无依据的受阻行代替实际尝试。 | applied |

- CR-20261207-103 · P1 case revision and user decisions

## Detailed Records

### CR-20261212-102 - 含未启动例的失败复核

- Section changed: scripts-and-validation
- Before: 一条例外会使同批失败无法复核。
- After: 原件与索引走同一证据核对。旧索引仍逐字段比对原件摘要及全部原步骤。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

- [CR-20261209-927 · Validate Chrome proposals before the attempt claim](../entries/2026/2026-12/CR-20261209-927-validate-chrome-review-plan.md)

- [CR-20261209-591](../entries/2026/2026-12/CR-20261209-591-p1-review-route.md) · P1 review dispatches the approved point on its own route.

- [CR-20261209-589](../entries/2026/2026-12/CR-20261209-589-chrome-p1-evidence.md) · Review Chrome P1 evidence.

- [CR-20261207-103](../entries/2026/2026-12/CR-20261207-103-web-exploration.md) · Use the selected P1 handoff and actual step evidence to revise wording, order or references. Keep conflicting expectations and unverified points visible. Record each reply and execute only an approved point.
