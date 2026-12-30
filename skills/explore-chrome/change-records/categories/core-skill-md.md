# core-skill-md

## Purpose

Record changes to core-skill-md.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-524 | core-skill-md | changed | 在原业务步骤内按当前页面和业务目标执行 Chrome 交互动作 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-521 | core-skill-md | changed | 从三个入口核对动态目标、交互选择与关联用例的适用能力 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-505 | core-skill-md | changed | 在原批次调用审核并接续同一对象 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-503 | core-skill-md | changed | 交互式 Chrome 步骤沿用标准执行和来源核对 | applied |


- 2026-12-13 · CR-20261213-406 · Coverage and recovery · changed · applied

- 2026-12-13 · CR-20261213-405 · Native dialogs · changed · applied

- 2026-12-13 · CR-20261213-407 · Verified writes · changed · applied

- 2026-12-12 · CR-20261212-404 · Technical impact · changed · applied

- 2026-12-12 · CR-20261212-403 · Chrome transient feedback · changed · applied

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-501 | core-skill-md | fixed | 按原用例核实双通道监测与缺口 | validated |
| 2026-12-12 | CR-20261212-101 | Guarded read-only checks | changed | Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof. | applied |

- 2026-12-12 · CR-20261212-099 · Distinguish scoped icons and canvas targets · applied

- 2026-12-12 · CR-20261212-100 · Object-bound write receipts · applied

- 2026-12-12 · CR-20261212-098 · Bind a button to the current business row · applied

- 2026-12-12 · CR-20261212-096 · Native selection by heading · applied

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-097 | core-skill-md | fixed | Frame-bound Chrome readback | applied |

- CR-20261209-089 · Offline P1 evidence comparison


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-831 | core-skill-md | changed | 按当前业务对象派发并以最新快照逐项判断 | applied |

## Detailed Records

### CR-20261214-524 - 在原业务步骤内按当前页面和业务目标执行 Chrome 交互动作

- Section changed: core-skill-md
- Before: 原关联流程仅适用于固定可见字段与已声明的动作组合，无法表达通用的多动作选择与业务行切换。
- After: 保留原批次与单步入口，新增所选套件的交互执行器。逐动作验证同页身份、当前快照和业务行，等待授权并重新核验后才可调用官方工具。回传脱敏引用，结果未知时停止。
- Why: Web 探索执行一致性与阶段报告 T24
- Impact: 既有运行原件保留。此执行器依赖主工作流核准范围、监测、写入预留、独立回读和登记。受控替身不计入真实业务验收。
- Validation: 本地合成测试 interactive_actor.test.cjs 及原入口定向回归，详见 T24 实现目录。
- Detail record: [CR-20261214-524](../entries/2026/2026-12/CR-20261214-524-web-consistency.md)


### CR-20261213-521 - 从三个入口核对动态目标、交互选择与关联用例的适用能力

- Section changed: core-skill-md
- Before: 套件目录没有列出三类触发条件。原执行器已支持对应处理，使用者缺少按当前动作判断覆盖与停点的共同入口。
- After: 通过所选套件目录及各包入口导航到原执行器，动作前逐项核对监测、写入保护、同页核验和登记。区分辅助缺口、安全后续、必验不足与不派发条件。保留独立交付边界。
- Why: Web 探索执行一致性与阶段报告 T21
- Impact: 既有运行原件保留。合成页适配器，不接触真实业务或模型。新对话发现与集成复核另验。
- Validation: 隔离阶段 scope21 两例只读，普通附注继续，必验无报错缺证。pytest test_exploration_navigation.py 及双路线回归见 T21 实现与回归。
- Detail record: [CR-20261213-521](../entries/2026/2026-12/CR-20261213-521-web-consistency.md)


### CR-20261213-505 - 在原批次调用审核并接续同一对象

- Section changed: core-skill-md
- Before: 原批次按整例串行，未核实关联计划，跨例的连续状态无法验证。
- After: 主入口核对双方批准的关联声明。原调用者、审核方共用已验证对象、会话与前序写入记录，交接和返回均独立回读。原始顺序与两例索引指向同一尝试。
- Why: Web 探索执行一致性与阶段报告 T05
- Impact: 既有运行原件保留。覆盖相邻且同页的关联计划。中断恢复、报告筛选与真实项目分别验收。
- Validation: test_linked_batch.py、test_linked.py 和 linked.test.cjs 核实原计划、同一对象、撤权和真实顺序。定向回归及现场证据见 T05 验收。
- Detail record: [CR-20261213-505](../entries/2026/2026-12/CR-20261213-505-web-consistency.md)


### CR-20261213-503 - 交互式 Chrome 步骤沿用标准执行和来源核对

- Section changed: core-skill-md
- Before: 动态选择未接入原步骤执行。再次整理的观察材料可凭自述获得标准监测标记。
- After: 主入口与独立入口使用当前官方快照选择、同页复核和原动作监测。按本轮计划及每步执行摘要核对采集来源，报告重建复核封存投影。人工与缺口另列。
- Why: Web 探索执行一致性与阶段报告 T03
- Impact: 既有运行原件保留。本机一致性检查。正式工具联验按所用提交单列。未证明宿主防篡改或安装状态。
- Validation: T03/实现与回归.md，interactive.test.cjs、test_interactive.py、test_delivery_origin.py 和分票验证日志
- Detail record: [CR-20261213-503](../entries/2026/2026-12/CR-20261213-503-web-consistency.md)


### CR-20261212-403 - Chrome transient feedback

- Section changed: core-skill-md
- Before: The final page state alone could mask an earlier visible error.
- After: Observe transient web feedback and classify independently of the business status.
- Why: UI-TEST #114 T03
- Impact: Local Chrome exploration and offline reporting
- Validation: Controlled step, publication and report tests
- Detail record: [CR-20261212-403](../entries/2026/2026-12/CR-20261212-403-transient-feedback.md)

### CR-20261212-101 - Guarded read-only checks

- Section changed · core-skill-md
- Before · A failed intermediate expectation prevented delivery of later checks.
- After · Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof.
- Why · UI-TEST #114 T01 requires independent progress and result evidence.
- Impact · The Chrome case maintains its existing formal review boundary.
- Validation · Controlled adapter, publication and report regressions.
- Detail record · [Guarded read-only checks](../entries/2026/2026-12/CR-20261212-101-chrome-read-progress.md)

### CR-20261212-097 - Frame-bound Chrome readback

- Section changed: core-skill-md
- Before: Top-level locators and snapshot matching could not isolate an embedded business document.
- After: Bind the approved frame across the MCP snapshot, Playwright readback and natural response. Validate the evidence at publication.
- Why: UI-TEST #97, C05 and C18.
- Impact: Same-page observations in Chrome and the shared Midscene callback.
- Validation: Offline adapter, observer and receipt regressions. Host acceptance is tracked separately.
- Detail record: [Frame-bound Chrome readback](../entries/2026/2026-12/CR-20261212-097-same-page-readback.md)


- [CR-20261209-925 · Chrome archive and same-tab evidence](../entries/2026/2026-12/CR-20261209-925-chrome-archive-and-binding.md)

- [CR-20261209-089](../entries/2026/2026-12/CR-20261209-089-chrome-p1.md)


### CR-20261212-096 - Native selection by heading

- Section changed: core-skill-md
- Before: Plans required a technical target and missing field labels blocked value-only evidence.
- After: Match a unique visible native dropdown under the approved heading and retain separate selection and label evidence.
- Why: UI-TEST #96, C01 and C15.
- Impact: Both Chrome entries use one approved plan per actual run. Existing fill plans keep their original checks.
- Validation: Local synthetic checks and separate browser verification recorded by the integration owner.
- Detail record: [CR-20261212-096](../entries/2026/2026-12/CR-20261212-096-native-selection.md)

### CR-20261212-098 - Bind a button to the current business row

- Section changed: core-skill-md
- Before: Technical targeting could not disambiguate same-name actions from a current business record.
- After: Match the visible identity, current ownership and fresh snapshot before dispatch. Keep exclusions.
- Why: UI-TEST #98, C14 and C17.
- Impact: Both entry paths share the original plan and delivery contract. No browser or host permissions added.
- Validation: Local controlled regressions. Official Chrome trial recorded separately by the integration owner.
- Detail record: [CR-20261212-098](../entries/2026/2026-12/CR-20261212-098-row-action.md)

### CR-20261212-201 - Parent actions

- Section changed: core-skill-md
- Before: One receipt did not explain the scope and sequence of a lookup and an entry click.
- After: Preserve independent readback, one-use action claims and the dialog stop under the original parents.
- Why: UI-TEST #101, C13.
- Impact: The main handoff and independent plan share this adapter and receipt.
- Validation: Local synthetic checks. Browser results are tracked by the integration owner.
- Detail record: [CR-20261212-201](../entries/2026/2026-12/CR-20261212-201-parent-actions.md)

### CR-20261212-099 - Distinguish scoped icons and canvas targets

- Section changed: core-skill-md
- Before: An image point alone could not establish the owner or distinguish an icon from a canvas.
- After: Check the approved region and single target, then use its UID or the separately authorized canvas route.
- Why: UI-TEST #99, C02, C09 and C16.
- Impact: Record host capabilities, original image, before and after observations, or the stop reason.
- Validation: Controlled package checks and separate local Chrome trial by the integration owner.
- Detail record: [CR-20261212-099](../entries/2026/2026-12/CR-20261212-099-visual-target.md)

### CR-20261212-100 - Object-bound write receipts

- Section changed: core-skill-md
- Before: No object-specific acknowledgement contract for a single approved write.
- After: Verify matching identity and preserve negative or uncertain outcomes.
- Why: UI-TEST #100 C19 and C20.
- Impact: Chrome caller and passive observer, opt-in only.
- Validation: Controlled events and publication checks in the ticket evidence.
- Detail record: [CR-20261212-100](../entries/2026/2026-12/CR-20261212-100-write-receipts.md)

### CR-20261212-404 - technical impact

- Section changed: core-skill-md
- Before: A single receipt summary could hide contradictory replies and related failures.
- After: Distinguish script and console observations, required detail results, missing proof and conflicting writes.
- Why: Preserve observed evidence independently of approval and write success.
- Impact: Chrome observation, delivery and review.
- Validation: T04 controlled write cases, HTML publication and package checks.
- Detail record: [Technical impact](../entries/2026/2026-12/CR-20261212-404-technical-impact.md)

### CR-20261213-405 - Native dialogs

- Section changed: core-skill-md, original Chrome step.
- Before: Web feedback alone could not prove a native prompt's ownership.
- After: Bind the native choice to the reserved plan and the triggering receipt.
- Why: Prevent implicit choices and duplicate submissions.
- Impact: Browser events, independent verification and publication retain different responsibilities.
- Validation: Controlled action and publication tests, isolated synthetic Chrome check.
- Detail record: [CR-20261213-405](../entries/2026/2026-12/CR-20261213-405-native-dialog.md)

### CR-20261213-407 - Verified writes

- Section changed: core-skill-md
- Before: Accepted clicks did not establish whether prerequisites remained valid.
- After: Recheck data, previous effects and approval for each distinct write. Verify continuation from the original observations.
- Why: Keep display failures without permitting unsafe dependent actions.
- Impact: Chrome reserved case execution and stage publication.
- Validation: T07 adapter, evidence, publication and package checks.
- Detail record: [Verified writes](../entries/2026/2026-12/CR-20261213-407-verified-write.md)

### CR-20261213-406 - Coverage and recovery

- Section changed: core-skill-md
- Before: Readback text could conceal clipping or an unavailable observer.
- After: Separate presentation, value, coverage, image timing and read-only recovery.
- Why: A recovered result cannot replace the first check.
- Impact: Scoped Chrome plans and offline daily reports.
- Validation: Controlled checks, package validation and isolated sample comparison tracked in T06.
- Detail record: [Coverage and recovery](../entries/2026/2026-12/CR-20261213-406-coverage-recovery.md)

### CR-20261213-501 - 按原用例核实双通道监测与缺口

- Section changed: core-skill-md
- Before: 计划缺省与无回执都可能被判为无异常。
- After: 按获准原件校验必验范围，分列两通道来源、已知事件和缺口。
- Why: 区分零事件、未观察及整理材料。
- Impact: Chrome 探索及统一报告，保留封存原件。
- Validation: T01 合成样本、首份报告、历史只读与定向回归。
- Detail record: [CR-20261213-501](../entries/2026/2026-12/CR-20261213-501-monitoring.md)

### CR-20261222-831 - 按当前业务对象派发并以最新快照逐项判断

- Section changed: SKILL.md, references/p0-runtime.md, scripts/{semantic,chrome_page,chrome_step,interactive,step_actions}.cjs, scripts/publish.py, tests/{semantic,chrome_page}.test.cjs, tests/test_semantic.py
- Before: 12c9b5a + efd51ed
- After: 两种入口使用最新区域、行、弹框和菜单，保留派发和快照引用，未知派发停止，封存逐项观察。旧计划继续按原约定核验。
- Why: #117 与 #160 使用同一交付入口
- Impact: explore-chrome 的探索交接
- Validation: node --test skills/explore-chrome/tests/semantic.test.cjs, pytest skills/explore-chrome/tests/test_semantic.py
- Detail record: [CR-20261222-831](../entries/2026/2026-12/CR-20261222-831-integration.md)
