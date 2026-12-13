# references-and-assets

## Purpose

Track references-and-assets decisions for exploration.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-514 | references-and-assets | changed | 保留采集故障并在离开唯一现场前复查整页 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-513 | references-and-assets | changed | 两条探索路线按原步骤留存整页 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-607 | references-and-assets | fixed | 在原步骤内连续观察获准接手及其回读 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-507 | references-and-assets | changed | 两条探索路线共用反馈与技术异常判定 | applied |


- 2026-12-13 · CR-20261213-414 · P1 引用原判和复核历史 · changed · validated

- 2026-12-12 · CR-20261212-103 · P1 approved actions · applied

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-097 | references-and-assets | fixed | Step-scoped passive observation | applied |

- 2026-12-12 · CR-20261212-202 · Scoped P1 evidence · applied

- CR-20261207-102 · Midscene-led exploration

- CR-20261127-075 · Case-scoped write pause.

- CR-20261127-077 · Recover a missing exploration step index.

## Detailed Records

### CR-20261213-514 - 保留采集故障并在离开唯一现场前复查整页

- Section changed: references-and-assets
- Before: 提交前无效原图不会阻止操作，独立回读与补拍记录缺少现场处置依据。
- After: 本机核对原图、对象和时点，故障及独立读值分开保存。只允许同页补拍，原许可下核实稳定详情后允许带缺口继续。报告呈现首次故障、修复与补拍，留存原结论。
- Why: Web 探索执行一致性与阶段报告 T14
- Impact: 既有运行原件保留。本机候选。执行方负责现场看图。原始证据不发布，实际模型与安装另验。
- Validation: onsite.test.cjs、onsite_mid.test.cjs、test_page_evidence.py、恢复回归和隔离现场见 T14 验收。
- Detail record: [CR-20261213-514](../entries/2026/2026-12/CR-20261213-514-web-consistency.md)


### CR-20261213-513 - 两条探索路线按原步骤留存整页

- Section changed: references-and-assets
- Before: 探索交付仅有视口或缺图，纯读与停点不能逐步核对整页。
- After: 按原步骤保留本地脱敏整页及独立定位视口。提交前、操作返回、最终读值、失败和获准滚动分别绑定同一对象与时点。报告按尝试核对回执和缺图，保留原判。
- Why: Web 探索执行一致性与阶段报告 T13
- Impact: 既有运行原件保留。本机合成材料，内容仍需看图核实。不表示模型验收或安装许可。
- Validation: capture_page、chrome_capture、page_faults、test_page_evidence 及时间线和接手回归，详见 T13 本机验收。
- Detail record: [CR-20261213-513](../entries/2026/2026-12/CR-20261213-513-web-consistency.md)


### CR-20261213-607 - 在原步骤内连续观察获准接手及其回读

- Section changed: references-and-assets
- Before: 首次尝试后观察已关闭，接手动作缺少异常观察，末次回读覆盖页面身份。
- After: 同一步保留两次回执及独立读值，在同一观察区间内分级。
- Why: Web 探索执行一致性与阶段报告 T07
- Impact: 保留既有低风险接手条件。未知写入不可重试。
- Validation: 离线阶段回归与接手结果矩阵。
- Detail record: [CR-20261213-607](../entries/2026/2026-12/CR-20261213-607-monitored-disclosure.md)


### CR-20261213-507 - 两条探索路线共用反馈与技术异常判定

- Section changed: references-and-assets
- Before: Midscene 普通动作只在声明观察时回读，交互选择未传到执行器，注入构造器一律显示为模型动作。
- After: 在单独和主入口共用的阶段内核对原预期，绑定页面与子文档，按唯一交互候选执行，记录实际执行方、独立回读、两个观察区间、正负向结果与迟到归属。外部回调不能提供标准覆盖。保留旧报告和正式执行来源。
- Why: Web 探索执行一致性与阶段报告 T07
- Impact: 既有运行原件保留。本机构造器匹配只证明加载的 SDK 导出身份，替身不证明模型运行。真实路线、模型授权和安装另验。
- Validation: stage_monitor.test.cjs 六项受控样本、Chrome 关联回归和阶段报告验证。来源、工作树增量扫描与各包结构检查见 T07 本地验证记录。
- Detail record: [CR-20261213-507](../entries/2026/2026-12/CR-20261213-507-web-consistency.md)


### CR-20261212-097 - Step-scoped passive observation

- Section changed: references-and-assets
- Before: Listeners stopped admitting new requests immediately after UI inspection.
- After: Keep one bounded request window, reject duplicate events and compare the approved UI baseline and current condition.
- Why: UI-TEST #97, C05 and C18.
- Impact: Same-page observations in Chrome and the shared Midscene callback.
- Validation: Offline adapter, observer and receipt regressions. Host acceptance is tracked separately.
- Detail record: [Step-scoped passive observation](../entries/2026/2026-12/CR-20261212-097-same-page-readback.md)


- [CR-20261209-926 · Chrome reference provenance](../entries/2026/2026-12/CR-20261209-926-chrome-reference-provenance.md)

### CR-20261209-290 - Verified Chrome P0 reuse

- Document the exact Chrome plan, business object and independent readback required by the P1 reference.
- [Detail record](../entries/2026/2026-12/CR-20261209-290-chrome-p0-reuse.md)

- [CR-20261207-102](../entries/2026/2026-12/CR-20261207-102-web-exploration.md) · Bind actions to the selected page, verify both visible fields and naturally observed business responses, preserve fresh failure scenes, and explore only evidenced P1 gaps and their arrival steps.

- [CR-20261127-075](../entries/2026/2026-11/CR-20261127-075-unknown-write.md) Explicit unknown captures respect scope and waiting cases have zero attempts.

- [CR-20261127-077](../entries/2026/2026-11/CR-20261127-077-archive-index.md)

### CR-20261212-202 - Scoped P1 evidence

- Section changed: references-and-assets
- Before: A locator change or a blocked label could discard a proven value. The two routes disagreed on missing images.
- After: Compare historical control values independently of image availability and carry the scoped proof into review.
- Why: UI-TEST #102, C10 and C12.
- Impact: P1 comparison and review only. No browser action or new run during comparison.
- Validation: Dual-entry and review regressions in tests/p1_facts.test.cjs.
- Detail record: [CR-20261212-202](../entries/2026/2026-12/CR-20261212-202-p1-facts.md)

### CR-20261212-103 - P1 approved actions

- Section changed: references-and-assets
- Before: All gaps and prerequisites were implicitly selected.
- After: Execute only approved gaps and necessary arrivals, preserving the full draft.
- Why: UI-TEST #103 C04, C10.
- Impact: New P1 requests and review handoffs.
- Validation: tests/p1_approval.test.cjs, see ticket receipt.
- Detail record: [CR-20261212-103](../entries/2026/2026-12/CR-20261212-103-approved-actions.md)

### CR-20261213-414 - P1 引用原判和复核历史

- Section changed: references-and-assets，P1 证据比对与复核。
- Before: 整步状态会遮蔽已核实的结果，原裁决未随引用交付。
- After: 按业务对象与断言核对，连带原失败、待审、缺证和历次改判。
- Why: 将已审核事实与审核过程判据分开。
- Impact: explore 只读原件，保持身份和逐项批准范围。
- Validation: 双入口 P1 受控回归，T07 与 T11 隔离对照。
- Detail record: [CR-20261213-414](../entries/2026/2026-12/CR-20261213-414-reviewed-facts.md)
