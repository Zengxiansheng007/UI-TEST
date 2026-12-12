# safety-and-governance

## Purpose

Record changes to safety-and-governance.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-409 | safety-and-governance | changed | 只读核对已登记报告、项目内原件和尝试身份。来源未知单列，身份冲突停下。 | applied |

- 2026-12-12 · CR-20261212-103 · P1 approved actions · applied

- 2026-12-12 · CR-20261212-202 · Scoped P1 evidence · applied

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- CR-20261207-103 · P1 case revision and user decisions

## Detailed Records

### CR-20261213-409 - 按批次复核 Chrome 待确认异常

- Section changed: safety-and-governance
- Before: 失败归因会略过业务成功的步骤，不能集中查看额外异常。
- After: 只读核对已登记报告、项目内原件和尝试身份。来源未知单列，身份冲突停下。
- Why: UI-TEST #114 T09
- Impact: 只读异常复核与下游成员范围。
- Validation: 真实 Chrome 原件离线查回和隔离样本测试。
- Detail record: [变更与核验](../entries/2026/2026-12/CR-20261213-409-anomaly-groups.md)

- [CR-20261209-927 · Validate Chrome proposals before the attempt claim](../entries/2026/2026-12/CR-20261209-927-validate-chrome-review-plan.md)

- [CR-20261209-591](../entries/2026/2026-12/CR-20261209-591-p1-review-route.md) · P1 review dispatches the approved point on its own route.

- [CR-20261207-103](../entries/2026/2026-12/CR-20261207-103-web-exploration.md) · Use the selected P1 handoff and actual step evidence to revise wording, order or references. Keep conflicting expectations and unverified points visible. Record each reply and execute only an approved point.

### CR-20261212-202 - Scoped P1 evidence

- Section changed: safety-and-governance
- Before: A blocked source step was treated as unresolved even for its verified value.
- After: Recheck an archived value against the original version and bound observations. Preserve gaps.
- Why: UI-TEST #102, C10 and C12.
- Impact: P1 comparison and review only. No browser action or new run during comparison.
- Validation: Dual-entry and review regressions in tests/p1_facts.test.cjs.
- Detail record: [CR-20261212-202](../entries/2026/2026-12/CR-20261212-202-p1-facts.md)

### CR-20261212-106 - Module reports

- Section changed: safety-and-governance
- Before: Consumers assumed a stage-local report.html.
- After: Check an out-of-run Chrome report against the sealed stage, product boundary and recorded body digest.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

### CR-20261212-103 - P1 approved actions

- Section changed: safety-and-governance
- Before: Review dropped the native selection risk level and action limit.
- After: Retain the original proposal and arrival stop in review.
- Why: UI-TEST #103 C04, C10.
- Impact: New P1 requests and review handoffs.
- Validation: tests/p1_approval.test.cjs, see ticket receipt.
- Detail record: [CR-20261212-103](../entries/2026/2026-12/CR-20261212-103-approved-actions.md)
