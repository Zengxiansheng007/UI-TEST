# references-and-assets

## Purpose

Record changes to references-and-assets.

## Outline

- 2026-12-13 · CR-20261213-415 · P1 获准抵达、异常证据和防重提 · changed · validated

- 2026-12-13 · CR-20261213-414 · P1 引用原判和复核历史 · changed · validated

- 2026-12-12 · CR-20261212-103 · P1 approved actions · applied

- 2026-12-12 · CR-20261212-202 · Scoped P1 evidence · applied

- CR-20261207-103 · P1 case revision and user decisions

## Detailed Records

- [CR-20261209-591](../entries/2026/2026-12/CR-20261209-591-p1-review-route.md) · P1 review dispatches the approved point on its own route.

- [CR-20261207-103](../entries/2026/2026-12/CR-20261207-103-web-exploration.md) · Use the selected P1 handoff and actual step evidence to revise wording, order or references. Keep conflicting expectations and unverified points visible. Record each reply and execute only an approved point.

### CR-20261212-202 - Scoped P1 evidence

- Section changed: references-and-assets
- Before: A blocked source step was treated as unresolved even for its verified value.
- After: Recheck an archived value against the original version and bound observations. Preserve gaps.
- Why: UI-TEST #102, C10 and C12.
- Impact: P1 comparison and review only. No browser action or new run during comparison.
- Validation: Dual-entry and review regressions in tests/p1_facts.test.cjs.
- Detail record: [CR-20261212-202](../entries/2026/2026-12/CR-20261212-202-p1-facts.md)

### CR-20261212-103 - P1 approved actions

- Section changed: references-and-assets
- Before: Review dropped the native selection risk level and action limit.
- After: Retain the original proposal and arrival stop in review.
- Why: UI-TEST #103 C04, C10.
- Impact: New P1 requests and review handoffs.
- Validation: tests/p1_approval.test.cjs, see ticket receipt.
- Detail record: [CR-20261212-103](../entries/2026/2026-12/CR-20261212-103-approved-actions.md)

### CR-20261213-414 - P1 引用原判和复核历史

- Section changed: references-and-assets，P1 证据比对与复核。
- Before: 整步状态会遮蔽已核实的结果，原裁决未随引用交付。
- After: 按业务对象与断言核对，连带原失败、待审、缺证和历次改判。
- Why: 将已审核事实与审核过程判据分开。
- Impact: review 只读原件，保持身份和逐项批准范围。
- Validation: 双入口 P1 受控回归，T07 与 T11 隔离对照。
- Detail record: [CR-20261213-414](../entries/2026/2026-12/CR-20261213-414-reviewed-facts.md)

### CR-20261213-415 - P1 获准抵达、异常证据和防重提

- Section changed: references-and-assets，补探、交接及新提议。
- Before: 改名后可能再次准备原提交，评审新提议另有派发路径。
- After: 核对原动作和已保留计划，带回抵达用途与本轮异常。
- Why: 区分继续探索、逐项许可与历史写入。
- Impact: review 保留原尝试和正式阶段权限边界。
- Validation: T15 定向受控回归，双入口隔离核对。
- Detail record: [CR-20261213-415](../entries/2026/2026-12/CR-20261213-415-approved-p1.md)
