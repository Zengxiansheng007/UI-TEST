# downstream-and-handoff

## Purpose

Record changes to downstream-and-handoff.

## Outline

- 2026-12-12 · CR-20261212-103 · P1 approved actions · applied

- 2026-12-12 · CR-20261212-202 · Scoped P1 evidence · applied

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- CR-20261207-103 · P1 case revision and user decisions

## Detailed Records

- [CR-20261209-927 · Validate Chrome proposals before the attempt claim](../entries/2026/2026-12/CR-20261209-927-validate-chrome-review-plan.md)

- [CR-20261209-591](../entries/2026/2026-12/CR-20261209-591-p1-review-route.md) · P1 review dispatches the approved point on its own route.

- [CR-20261209-589](../entries/2026/2026-12/CR-20261209-589-chrome-p1-evidence.md) · Review Chrome P1 evidence.

- [CR-20261207-103](../entries/2026/2026-12/CR-20261207-103-web-exploration.md) · Use the selected P1 handoff and actual step evidence to revise wording, order or references. Keep conflicting expectations and unverified points visible. Record each reply and execute only an approved point.

### CR-20261212-202 - Scoped P1 evidence

- Section changed: downstream-and-handoff
- Before: A blocked source step was treated as unresolved even for its verified value.
- After: Recheck an archived value against the original version and bound observations. Preserve gaps.
- Why: UI-TEST #102, C10 and C12.
- Impact: P1 comparison and review only. No browser action or new run during comparison.
- Validation: Dual-entry and review regressions in tests/p1_facts.test.cjs.
- Detail record: [CR-20261212-202](../entries/2026/2026-12/CR-20261212-202-p1-facts.md)

### CR-20261212-106 - Module reports

- Section changed: downstream-and-handoff
- Before: Consumers assumed a stage-local report.html.
- After: Check an out-of-run Chrome report against the sealed stage, product boundary and recorded body digest.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

### CR-20261212-103 - P1 approved actions

- Section changed: downstream-and-handoff
- Before: Review dropped the native selection risk level and action limit.
- After: Retain the original proposal and arrival stop in review.
- Why: UI-TEST #103 C04, C10.
- Impact: New P1 requests and review handoffs.
- Validation: tests/p1_approval.test.cjs, see ticket receipt.
- Detail record: [CR-20261212-103](../entries/2026/2026-12/CR-20261212-103-approved-actions.md)
