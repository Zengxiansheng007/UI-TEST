# scripts-and-validation

## Purpose

Track changes to step evidence.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-537 | scripts-and-validation | changed | 两条探索路线逐时点保留已确认 POC 的业务原件 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-520 | scripts-and-validation | changed | 同一运行的日常重建、离线复核与原件查回 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-514 | scripts-and-validation | changed | 保留封存的截图故障和未进入的关联用例 | applied |


- [CR-20261212-113 · Chrome response evidence](../entries/2026/2026-12/CR-20261212-113-linked-feedback.md)

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-416 | scripts-and-validation | changed | 按归档对象核对原图 | applied |
| 2026-12-12 | CR-20261212-102 | 混批步骤证据与缺口 | fixed | 核查已绑定的步骤材料，缺少核对证据时指出原件内的具体缺口。 | applied |

CR-20261127-069 · Standalone exploration


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-819 | scripts-and-validation | changed | 区分未启动原稿和动作记录 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-906 | scripts-and-validation | changed | 核对 Chrome 原生只读快照的零派发计数 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-919 | scripts-and-validation | changed | 区分计划快照调用与历史零计数 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-924 | scripts-and-validation | changed | 明确只读原件兼容性的注释 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-24 | CR-20261224-293 | scripts-and-validation | changed | 识别交互式同页只读快照的执行材料 | applied |

## Detailed Records

### CR-20261214-537 - 两条探索路线逐时点保留已确认 POC 的业务原件

- Section changed: scripts-and-validation
- Before: 标准入口拒绝获准的测试项目，批次遗漏嵌套范围，页面遮罩和提示截断导致人员及反馈原件不完整。
- After: 核对逐票项目、原批准与当前业务画面。标准及交互采集保留业务原值和长提示，视口、整页、只读补图和缺口单列。发现凭据或项目变化即停。
- Why: Web 探索执行一致性与阶段报告 T37
- Impact: 既有运行原件保留。项目适配器仍负责认证隔离与视觉核查。测试仅用本机样本、官方浏览器工具与受控模型替身。独立双审、真实业务、全局安装另验。
- Validation: test_standard_originals.py、feedback.test.cjs 与 test_feedback.py 覆盖授权、采集和反馈。隔离双路线各 7 步含预设失败。T37 验收与受控原始日志分列。
- Detail record: [CR-20261214-537](../entries/2026/2026-12/CR-20261214-537-web-consistency.md)


### CR-20261214-520 - 同一运行的日常重建、离线复核与原件查回

- Section changed: scripts-and-validation
- Before: 补拍、历史摘要及搬移图片缺少同链接重建和单文件独立校验。
- After: 核对原运行、回执和原图。重建保留旧版及决定，预期修订单列。按同版复用业务意见，导出件独立核验。
- Why: Web 探索执行一致性与阶段报告 T20
- Impact: 既有运行原件保留。只在本地合成副本验证。真实审阅、授权和安装由宿主独立核实。
- Validation: test_report_lifecycle.py、test_portable_report.py；本机隔离样本核对历史摘要、补拍与负例。
- Detail record: [CR-20261214-520](../entries/2026/2026-12/CR-20261214-520-web-consistency.md)


### CR-20261213-514 - 保留封存的截图故障和未进入的关联用例

- Section changed: scripts-and-validation
- Before: 真实采集在点击前停住时，缺少成功截图和业务动作，证据索引拒绝登记该停点。上例受阻时未执行的关联用例带有关系标识，也不能被原有索引识别。
- After: 采信有对应原始请求和缺图理由的提交前停点，核对原步骤和原尝试。只接收序号、角色均有效的关联标识。未启动下游不计执行，原停点不计成功或写入。
- Why: Web 探索执行一致性与阶段报告 T14
- Impact: 既有运行原件保留。隔离验证。实际项目执行、分发与安装另验。
- Validation: test_linked.py 对照原始采集失败、篡改、无原件、重新发布和下游未执行。test_chrome_receipts.py 核对既有占位拒绝。
- Detail record: [CR-20261213-514](../entries/2026/2026-12/CR-20261213-514-web-consistency.md)


### CR-20261212-102 - 混批步骤证据与缺口

- Section changed: scripts-and-validation
- Before: 交付与独立读取使用不同的空步骤规则。
- After: 核对实际步骤前缀和停点，未启动只给计划和原因指针，已尝试但损坏时返回原件缺口。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

### CR-20261209-385 - Chrome step evidence

- Use the shared exploration-stage identity for step indexing and preserve the original observation pointers and unexecuted stage boundary.
- [Detail record](../entries/2026/2026-12/CR-20261209-385-chrome-step-evidence.md)

- [CR-20261127-069 · Standalone exploration](../entries/2026/2026-11/CR-20261127-069-standalone-exploration.md) — Exploration batch publication can index the observations preceding a stop, including a stage with unstarted or blocked empty attempts. Direct requests for missing step material retain the existing error.

### CR-20261212-113 - Chrome response evidence

- Section changed: scripts-and-validation
- Before: Chrome write observations with only interface_result showed a missing response.
- After: Check page identity, object, timing and response attribution before indexing.
- Why: Independent review of #113 found a conflict with the original write receipt.
- Impact: No new requests and no values, headers or bodies in the summary.
- Validation: Chrome receipt regression, stale/foreign cases and existing evidence tests.
- Detail record: [Chrome response evidence](../entries/2026/2026-12/CR-20261212-113-linked-feedback.md)

### CR-20261213-416 - 按归档对象核对原图

- Section changed: scripts-and-validation
- Before: 已裁决的 Chrome 批次在离线环境缺少复核核验。
- After: 离线索引只从本包调用方提供的归档证据获取图片摘要。活动批次仍执行原路径边界。
- Why: UI-TEST #114 T16，N12、N14、N17。
- Impact: 仅隔离归档核验，沿用原判及操作授权。
- Validation: 本机 T16 隔离归档恢复和离线回归，见详情。
- Detail record: [CR-20261213-416](../entries/2026/2026-12/CR-20261213-416-archive-review.md)

### CR-20261222-819 - 区分未启动原稿和动作记录

- Section changed: scripts/__init__.py
- Before: b051af3
- After: 允许未启动回执携带与计划一致的原稿，仍禁止加入浏览器绑定或伪造动作。
- Why: #117 与 #172 使用同一交付入口
- Impact: evidence 的探索交接
- Validation: pytest test_evidence_entry.py 及未启动对照
- Detail record: [CR-20261222-819](../entries/2026/2026-12/CR-20261222-819-integration.md)

### CR-20261222-906 - 核对 Chrome 原生只读快照的零派发计数

- Section changed: scripts/__init__.py、tests/test_evidence_entry.py
- Before: 70f84da
- After: 原生 read + take_snapshot 明确记录整型零派发时核对语义定位与绑定页面。已完成观察须对应同页同次 Codex 原生快照，未收到回复的停点仍保留。旧格式缺少步骤计数时沿用原计数。
- Why: #117 #160 #165 原生快照属于观察，计入派发会误拒有效回执
- Impact: evidence 的探索交接
- Validation: pytest -q skills/evidence/tests/test_evidence_entry.py，5 项通过。隔离回执副本派发 0、1、0，逐项结果通过。
- Detail record: [CR-20261222-906](../entries/2026/2026-12/CR-20261222-906-integration.md)

### CR-20261222-919 - 区分计划快照调用与历史零计数

- Section changed: scripts/__init__.py, tests/test_evidence_entry.py
- Before: 4801a68
- After: 新版计划中指定的快照调用计一次，保留旧原生读取零派发与无显式计数的存量格式。校验读取来源、同页身份、调用与合计，不增加写入次数。
- Why: #117 与 #172 使用同一交付入口
- Impact: evidence 的探索交接
- Validation: 取证入口 5 项通过，含旧版、新版和反例
- Detail record: [CR-20261222-919](../entries/2026/2026-12/CR-20261222-919-integration.md)

### CR-20261222-924 - 明确只读原件兼容性的注释

- Section changed: scripts/__init__.py, tests/test_evidence_entry.py
- Before: 76e7b7e
- After: 按规范使用中文说明未返回、历史格式及业务结果的归属。校验逻辑未变。
- Why: #117 与 #172 使用同一交付入口
- Impact: evidence 的探索交接
- Validation: 证据入口跨版本正反例通过。
- Detail record: [CR-20261222-924](../entries/2026/2026-12/CR-20261222-924-integration.md)

### CR-20261224-293 - 识别交互式同页只读快照的执行材料

- Section changed: scripts/__init__.py、../ui-test/tests/test_snapshot_publication.py
- Before: 909f9d37
- After: 缺图不抹除可验证的原生读取。仅识别固定浏览器页面、同一次原生快照、回执引用、摘要及零业务动作的交互式只读记录。沿用原有完整性校验。
- Why: #117 与 #171 使用同一交付入口
- Impact: evidence 的探索交接
- Validation: pytest ../ui-test/tests/test_snapshot_publication.py
- Detail record: [CR-20261224-293](../entries/2026/2026-12/CR-20261224-293-interactive.md)
