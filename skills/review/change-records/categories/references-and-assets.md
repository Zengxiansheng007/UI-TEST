# references-and-assets

## Purpose

Record changes to references-and-assets.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-23 | CR-20261223-781 | references-and-assets | fixed | 在所选套件预检 Chrome 评审提议 | applied |
| 2026-12-23 | CR-20261223-776 | 复核操作说明 | fixed | 首次评审和重开均复核原生输入及原件 | applied |
| 2026-12-15 | CR-20261215-532 | references-and-assets | changed | P1 原目标只读补查与新增目标集中选择 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-510 | references-and-assets | changed | 按原始事实引用双路线 P0 并限定 P1 补探 | applied |


- 2026-12-13 · CR-20261213-415 · P1 获准抵达、异常证据和防重提 · changed · validated

- 2026-12-13 · CR-20261213-414 · P1 引用原判和复核历史 · changed · validated

- 2026-12-12 · CR-20261212-103 · P1 approved actions · applied

- 2026-12-12 · CR-20261212-202 · Scoped P1 evidence · applied

- CR-20261207-103 · P1 case revision and user decisions

## Detailed Records

### CR-20261215-532 - P1 原目标只读补查与新增目标集中选择

- Section changed: references-and-assets
- Before: Midscene 只按显式步骤清单补探，原范围缺证也需重新选择。
- After: 对照封存计划与原始观察，已准的原目标读值仅做必要抵达和补查。新增目标及缺少的许可一次列出，逐项核对选择和许可。保留原失败、监测缺口与待审事实。重开复用交接。Chrome 逐项批准和异常决定继续独立。
- Why: Web 探索执行一致性与阶段报告 T32
- Impact: 既有运行原件保留。合成页面、受控替身。正式业务、外部模型和独立宿主边界另验。
- Validation: tests/p1_consistency.test.cjs 及 P1 双路线、授权和尝试回归。详见本地 T32 验收。
- Detail record: [CR-20261215-532](../entries/2026/2026-12/CR-20261215-532-web-consistency.md)


### CR-20261213-510 - 按原始事实引用双路线 P0 并限定 P1 补探

- Section changed: references-and-assets
- Before: 原来只重放 Chrome 答复，部分独立读值无法跨路线复用。改名后的写入和评审提议缺少一致的历史核对。
- After: 两包独立核实原计划、同次读值、原图指针、差异和两种复核历史。新提议和初稿按已批准项、必要抵达与预留记录限制派发。
- Why: Web 探索执行一致性与阶段报告 T10
- Impact: 既有运行原件保留。隔离样本，仅验证候选入口。执行者仍需核对真实身份、动作及本轮批准。
- Validation: T10/验收.md。四种组合、终态与禁错、改判、只读复入、暂缓、局部批准与跨路线禁重提。
- Detail record: [CR-20261213-510](../entries/2026/2026-12/CR-20261213-510-web-consistency.md)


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

### CR-20261223-776 - 首次评审和重开均复核原生输入及原件

- Section changed: 复核操作说明。scripts/p1_review.cjs、references/p1-review.md
- Before: 首次评审时仅改变初稿 data 仍可采纳原结论。有整页标记的有效原件也会被拒绝。
- After: 从选定套件定位来源子包，首次和重开都核实原稿、输入数据、来源及逐项事实，重新验证必验原图。
- Why: #163 只沿用可归属到同一目标、同一输入和时点的事实，保留缺项并避免重提。
- Impact: 已有交接的离线查回、新评审和 Chrome 提议防重提检查。未变更既有权限或历史原件。
- Validation: 纯离线原生 P1 回归 27 项通过，细分整页证明状态及复核后定向 8 项通过。
- Detail record: [CR-20261223-776](../entries/2026/2026-12/CR-20261223-776-p1-source-review.md)

### CR-20261223-781 - 在所选套件预检 Chrome 评审提议

- Section changed: scripts/p1_review.cjs、references/p1-review.md
- Before: 异地 Chrome 子包预检提议时可先加载另一套件的共享观察器。
- After: 提议与后续计划预检一律显式传入本轮主包，沿用同一解释器。分开复核视觉依据、页面受理和接口归属。
- Why: #163 要求核对原件适用性，不能用缺失的辅助证据否定独立事实。
- Impact: P1 新提议的预检和既有交接查回。已有报告和写入许可不变。
- Validation: 离线复现与回归见 checks/163/final-b58740e/验收.md。新增行敏感字段扫描未命中，见同目录 scan.log。
- Detail record: [CR-20261223-781](../entries/2026/2026-12/CR-20261223-781-p1-original-review.md)
