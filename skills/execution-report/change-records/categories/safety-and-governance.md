# safety-and-governance

## Purpose

Record changes to safety-and-governance.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-29 | CR-20261229-312 | safety-and-governance | fixed | 按完整报告核验登记重试 | applied |
| 2026-12-28 | CR-20261228-821 | safety-and-governance | fixed | 验证依赖中断时的业务判定和负向尝试缺口 | applied |
| 2026-12-28 | CR-20261228-818 | safety-and-governance | fixed | 保留负向尝试缺口和独立观察 | applied |
| 2026-12-27 | CR-20261227-758 | safety-and-governance | fixed | 分列交互操作、实际工具及已核补拍 | applied |
| 2026-12-23 | CR-20261223-987 | safety-and-governance | fixed | 保留辅助图警示和缺图结论，防止将相同像素当成同一业务状态 | applied |
| 2026-12-23 | CR-20261223-780 | safety-and-governance | fixed | 校验整页及补拍的现场复核依据 | applied |
| 2026-12-23 | CR-20261223-986 | safety-and-governance | fixed | 补拍和选图核对同一状态依据 | applied |
| 2026-12-23 | CR-20261223-985 | safety-and-governance | fixed | 代表图与报告核对同一条补拍链 | applied |
| 2026-12-23 | CR-20261223-965 | safety-and-governance | fixed | 核实关键图来源并隔离登录及恢复画面 | applied |
| 2026-12-20 | CR-20261220-117 | safety-and-governance | fixed | 盲审和格式复核按稳定 ID 关联查回步骤 | applied |
| 2026-12-19 | CR-20261219-802 | safety-and-governance | fixed | 两出口共用登录和恢复凭据标签过滤 | applied |
| 2026-12-19 | CR-20261219-801 | safety-and-governance | changed | 受控账号不展示值，未知状态不推定输入或结果 | applied |
| 2026-12-14 | CR-20261214-539 | safety-and-governance | changed | 按原步骤对照人员、反馈与离线交付 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-713 | safety-and-governance | changed | 单列未归属的短暂提示原图 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-618 | safety-and-governance | changed | 按已封存的初审版本核对格式复查 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-513 | safety-and-governance | changed | 按写动作核对整页回执并保留各步可见内容 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-520 | safety-and-governance | changed | 同一运行的日常重建、离线复核与原件查回 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-519 | safety-and-governance | changed | 日常报告同版独立校验与逐项裁决 | applied |
| 2026-12-13 | CR-20261213-515 | safety-and-governance | changed | 在执行方只读重访稳定结果并独立统计整页缺口 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-518 | safety-and-governance | changed | 独立格式复核与原件修正复查 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-517 | safety-and-governance | changed | 独立业务初判封存后再对照执行原判 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-417 | safety-and-governance | fixed | 复核后区分当前裁决与原始建议 | validated |

- 2026-12-13 · CR-20261213-406 · Coverage and recovery · changed · applied

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-413 | safety-and-governance | changed | 重发保留复核登记 | validated |
| 2026-12-13 | CR-20261213-410 | safety-and-governance | changed | 混批首版与原步骤 | validated |

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-411 | safety-and-governance | changed | 只处理独立的额外异常，禁止扩权、擅改原判或派发业务操作。 | validated |

- 2026-12-12 · CR-20261212-404 · Technical impact · changed · applied

- 2026-12-12 · CR-20261212-403 · Chrome transient feedback · changed · applied

- [CR-20261212-108 · Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

- [CR-20261212-107 · Shared reports](../entries/2026/2026-12/CR-20261212-107-shared-reports.md)

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- [CR-20261212-105 · Daily stage screenshots](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

- CR-20261207-101 · Exploration evidence


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-862 | safety-and-governance | changed | 逐项采信本次原生断言并核对封存件 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-874 | safety-and-governance | changed | 按原稿判断唯一必验整页是否充分 | applied |

## Detailed Records

### CR-20261229-312 - 按完整报告核验登记重试

- Section changed: scripts/stage_report.py
- Before: 同一页面在登记中断后重试被误判为冲突。
- After: 完整渲染后逐字节比对，冲突时不写入摘要、索引或报告。
- Why: #199 原运行交付恢复。
- Impact: 保留首次判定版本及原始回执，来源不一致时拒绝重发。
- Validation: 重发与冲突、模块归属，见明细。
- Detail record: [CR-20261229-312](../entries/2026/2026-12/CR-20261229-312-sealed-retry.md)

### CR-20261223-986 - 补拍和选图核对同一状态依据

- Section changed: scripts/page_proof.py、stage_report.py、observations.py 及对应报告和复核回归。
- Before: 缺少状态编号时，状态文字冲突的补拍仍可能被当作直接证据。
- After: 沿用选图的状态依据，冲突保留原缺口及索引，复核不认定为已修复。
- Why: #165 对应 b58740e 规格复审第 5 项。
- Impact: 报告正文、索引、盲评与离线重建。未改原始证据。
- Validation: 见 checks/165/b58740e/regression.log、scan.json。
- Detail record: [CR-20261223-986](../entries/2026/2026-12/CR-20261223-986-observed-state.md)

### CR-20261223-985 - 代表图与报告核对同一条补拍链

- Section changed: scripts/page_proof.py, stage_report.py, observations.py, review_repairs.py 及对应离线报告测试。
- Before: 代表图只核补拍所处节点，原文档不一致的图也可能排在合格原图之前。
- After: 先按步骤核对原请求、故障、状态、文档、复核及时点，再按首选标志挑图。保留原件与限制。
- Why: 纠正 #165 规格复审第 6 项及复核重认错状态的同类问题。
- Impact: 日常及打包报告、证据索引和盲评。未重新执行操作，未改写旧报告。
- Validation: 150 项受控回归通过。见 checks/165/cd2cb69/regression.log。
- Detail record: [CR-20261223-985](../entries/2026/2026-12/CR-20261223-985-retake-proof.md)

### CR-20261220-117 - 盲审和格式复核按稳定 ID 关联查回步骤

- Section changed: safety-and-governance
- Before: 首次写入对象和独立查回缺少可追溯的关联。
- After: 仅传递稳定 ID 和按序的步骤 ID。实际读值保留在被引用的步骤内。
- Why: #140、#141 复核需要区分初次对象和后续查回。
- Impact: 只改变带完整查回凭据的探索材料。
- Validation: test_readback_reference.py 及隔离两笔写入交付。
- Detail record: [记录](../entries/2026/2026-12/CR-20261220-117-readback-reference.md)


### CR-20261219-802 - 优先展示业务整页，按同一步传递可核对的实际输入

- Section changed: 两出口共用登录和恢复凭据标签过滤
- Before: 首张可点图片可能是定位辅助，盲评缺少业务输入，部分恢复字段未过滤。
- After: 先展示本步直接业务整页，按同一步过滤并传递业务标量。
- Why: 独立复判需要同版证据与身份边界。
- Impact: Midscene、Chrome 探索日常与离线视图及对应业务复判。
- Validation: 见明细中的离线合成复现、修复及回归。
- Detail record: [CR-20261219-802](../entries/2026/2026-12/CR-20261219-802-step-evidence.md)


### CR-20261219-801 - 在探索步骤内并排查看输入、预期、实际与截图

- Section changed: 受控账号不展示值，未知状态不推定输入或结果
- Before: 输入数据缺少专属位置，技术信息与业务判断混排。
- After: 以同一尝试和步骤展示原始业务事实，保留证据链接和技术详情。
- Why: 工程师需要一眼对照步骤、原输入、预期、实际和现场图。
- Impact: Midscene 和 Chrome 探索的日常与离线报告。
- Validation: 见明细中的离线合成回归，现场审阅另行记录。
- Detail record: [CR-20261219-801](../entries/2026/2026-12/CR-20261219-801-business-step.md)


### CR-20261214-539 - 按原步骤对照人员、反馈与离线交付

- Section changed: safety-and-governance
- Before: 盲审图片缺少所核对象，单文件自校验不能核实同版日常原件。
- After: 盲审按对象和步骤交接原值，保留已封存旧版。便携复核可在交接和收件时只读核对登记阶段的同版正文、内嵌原图、反馈和缺口。冲突按锚点报告。
- Why: Web 探索执行一致性与阶段报告 T39
- Impact: 既有运行原件保留。独立代理需另行逐图核实，不以程序比对代替。仅合成材料，真实业务、独立宿主与全局安装另验。
- Validation: test_dual_review.py 两条路线及五个反例通过。两版交接输入与 T39 运行和校验日志本机留存。
- Detail record: [CR-20261214-539](../entries/2026/2026-12/CR-20261214-539-web-consistency.md)


### CR-20261214-713 - 单列未归属的短暂提示原图

- Section changed: safety-and-governance
- Before: 通用提示只留文字。它可能在正式回执到达或观察结束前消失，等待人工核图还可能错过下一条提示。
- After: 写入返回后在原观察区间内另拍一张未归属消息或提示。取图与目检分开，记录动作、时点及可见事件。单列补充图，不据此认定受理或替代正式回执和稳定结果。共用监测与离线复核保留旧记录。
- Why: Web 探索执行一致性与阶段报告 T13
- Impact: 既有运行原件保留。只验证观察器和报告。合成事件不证明实际项目成功。历史时点缺图不补造。
- Validation: 本地隔离测试对照旧版本漏图与修复后同页补图，覆盖随后明确回执、仅有通用提示、确认框和旧版回执。见 T13 复审的 red-flash-baseline、green-flash2、components 和双路线回归记录。
- Detail record: [CR-20261214-713](../entries/2026/2026-12/CR-20261214-713-web-consistency.md)


### CR-20261214-618 - 按已封存的初审版本核对格式复查

- Section changed: safety-and-governance
- Before: 追加格式指导后，重新按最新提示计算旧任务会拒绝已封存且来源未变的初审。
- After: 仅对已交回且摘要绑定的旧版 appearance-v2 核验已知说明摘要、完整任务及原意见。历史补图条件、交付来源和版本仍按原件重算。独立新副本沿用最新指导，不修改历史材料。
- Why: Web 探索执行一致性与阶段报告 T18
- Impact: 既有运行原件保留。仅合成意见验证交接。独立看图由现场另行实施。不接纳未知旧说明。
- Validation: 本地 #117 集成复审 995021c7，格式、补图与双检回归 49 项。含正确、改字、未知、摘要冲突、事实变动和来源变动六例。见 report.log。
- Detail record: [CR-20261214-618](../entries/2026/2026-12/CR-20261214-618-web-consistency.md)


### CR-20261214-513 - 按写动作核对整页回执并保留各步可见内容

- Section changed: safety-and-governance
- Before: 工具返回时可能尚无回执。通用图注导致跨步借图，空原因和换行改变了读者看到的内容。
- After: 使用同页被动提示、写入标记、调用及取图时点，独立保留结果。无确认时说明缺口。按动作归组并保留原图索引，跨步复用需共同状态依据。省略空原因，读值与图注保留空白并转义。历史原件及封存字段不改。
- Why: Web 探索执行一致性与阶段报告 T13
- Impact: 既有运行原件保留。仅隔离合成回归。真实执行、可读性和效果由现场另验，不改变写入许可。
- Validation: 本地 T13 集成复审 b2e08795，交互等待、投影、标准反馈、登记重开、报告重建及格式对照。见该轮实施记录与对应日志。
- Detail record: [CR-20261214-513](../entries/2026/2026-12/CR-20261214-513-web-consistency.md)


### CR-20261214-520 - 同一运行的日常重建、离线复核与原件查回

- Section changed: safety-and-governance
- Before: 补拍、历史摘要及搬移图片缺少同链接重建和单文件独立校验。
- After: 核对原运行、回执和原图。重建保留旧版及决定，预期修订单列。按同版复用业务意见，导出件独立核验。
- Why: Web 探索执行一致性与阶段报告 T20
- Impact: 既有运行原件保留。只在本地合成副本验证。真实审阅、授权和安装由宿主独立核实。
- Validation: test_report_lifecycle.py、test_portable_report.py；本机隔离样本核对历史摘要、补拍与负例。
- Detail record: [CR-20261214-520](../entries/2026/2026-12/CR-20261214-520-web-consistency.md)


### CR-20261214-519 - 日常报告同版独立校验与逐项裁决

- Section changed: safety-and-governance
- Before: 两路独立判定缺少同版展示、恢复和用户处理入口。
- After: 沿用已选套件登记、业务两轮封存、格式逐图验收与批末答复约束。原链接保存进度、覆盖、争议及答复。更正材料重新双检。
- Why: Web 探索执行一致性与阶段报告 T19
- Impact: 既有运行原件保留。程序核对同版身份和范围，实际独立上下文及其操作仍须宿主核验。无业务重放或安装。
- Validation: test_dual_review.py 及 T19 的实现与回归记录。先复现两处缺失，另查出显式纠正误失败后统计未变，修复后五项通过。
- Detail record: [CR-20261214-519](../entries/2026/2026-12/CR-20261214-519-web-consistency.md)

### CR-20261213-515 - 在执行方只读重访稳定结果并独立统计整页缺口

- Section changed: safety-and-governance
- Before: 离页前可保留稳定状态，但无法关联新图，唯一必验整页缺失时可能误计通过。
- After: 在原许可下分路线验证标准来源、原页面、对象、版本与稳定结果，采集时重新核对，回执只追加。报告读取补拍原件，保留原缺口并分开列出业务和页面质量。
- Why: Web 探索执行一致性与阶段报告 T15
- Impact: 既有运行原件保留。本机候选。宿主负责核准当前身份、只读重访许可和实际画面。未执行外部模型或全局安装。
- Validation: revisit.test.cjs、test_original_page.py、test_revisit.py 和本机隔离演练见 T15 验收。
- 同版复核用原请求和采集回执核对补拍。历史无图关系须单列，保留被拒原件和未补缺口。
- Detail record: [CR-20261213-515](../entries/2026/2026-12/CR-20261213-515-web-consistency.md)


### CR-20261213-518 - 独立格式复核与原件修正复查\n\n- Follow-up: 实际审阅任务随清单提供，原文件与放大查看器各自记录头尾内容。未核实的图片不计作通过，保留旧意见。

- Section changed: safety-and-governance
- Before: 业务交接已绑定版本，但没有实际页面和原图的独立格式交接、受影响范围及修正复查。
- After: 交付时向独立格式代理提供同版正文、摘要、时间线和原图索引。按每个锚点核对原序与覆盖，区分呈现问题、原件缺口和未查。仅对原件可核对的呈现意见重新生成离线副本，关联前版意见并重新复核。
- Why: Web 探索执行一致性与阶段报告 T18
- Impact: 既有运行原件保留。宿主负责真实身份、权限和独立调度。程序验证交接、覆盖及版本，不自行证明看图或判读正确。未授权业务操作、模型调用或全局安装。
- Validation: test_appearance_review.py、业务复判、页面整图和时间线隔离回归，真实交付复核按 T18 分票记录。
- Detail record: [CR-20261213-518](../entries/2026/2026-12/CR-20261213-518-web-consistency.md)


### CR-20261213-517 - 独立业务初判封存后再对照执行原判

- Section changed: safety-and-governance
- Before: 统一报告可读，但交付正文、摘要和执行原件都含原判，缺少只读独立判断和同版交回的接口。
- After: 统一生成器返回版本，证据索引保存最小事实和原判。首轮只投影原预期、身份时点、回读、自然响应及改名原图。按步骤和整例核对依据后封存原始意见，仅向同一代理释放对照，复查版本、原图、尝试、覆盖与同一意见。旧意见不能覆盖现版。 盲审按白名单补齐两路线的交互事实，展示和修图复核共用批次标记校验。 首轮按原序号补齐迟到事件关联的只读请求，去重并保留响应与终态时点。 盲审单列明确未派发写动作的匹配请求，保留时点和原序号。
- Why: Web 探索执行一致性与阶段报告 T17
- Impact: 既有运行原件保留。程序校验绑定和覆盖。宿主负责独立调度、权限、范围和真实回传，不据本地摘要认证身份。未调用客户系统或外部模型，双检汇总与安装资格另验。
- Validation: test_business_review.py、test_timeline.py 及统一交付回归。独立上下文用五例隔离样本实查十个锚点，两项相反差异、两项一致和一项缺证。见 T17 本地分票记录。
- Detail record: [CR-20261213-517](../entries/2026/2026-12/CR-20261213-517-web-consistency.md)


### CR-20261213-417 - 复核后区分当前裁决与原始建议

- Section changed: safety-and-governance
- Before: 当前裁决已生效，标题下仍直接显示原始待审建议。
- After: 标题使用当前复核结论，步骤保留明确标注的原始建议。其他未决事项、独立失败与历史答复继续按原范围呈现。
- Why: 同批计划需贯通执行、交付及复核。
- Impact: 仅 Chrome 探索，既有正式执行条件不变。
- Validation: T17 本机实跑与受控回归，详见详情。
- Detail record: [CR-20261213-417](../entries/2026/2026-12/CR-20261213-417-batch-handoff.md)

### CR-20261213-410 - 混批首版与原步骤

- Section changed: safety-and-governance
- Before: 首版缺少待审与风险汇总。
- After: 首次交付和复核共用原件判定。按用例与分支核对完整、中断、未启动和最终通过数，从待审组及各类问题进入对应尝试的原步骤。保留原始图片或缺图原因。
- Why: 同一批次需要区分实际进度和最终通过。
- Impact: Chrome 探索首版及其复核交接。
- Validation: 受控混批及主入口回归，详见记录。
- Detail record: [CR-20261213-410](../entries/2026/2026-12/CR-20261213-410-mixed-batch.md)

### CR-20261213-411 - 更新原阶段报告的复核结论

- Section changed: safety-and-governance
- Before: 仅可读取额外异常的初判。
- After: 只处理独立的额外异常，禁止扩权、擅改原判或派发业务操作。
- Why: UI-TEST #114 T11 及 Q008。
- Impact: 从封存原件和本批有效答复呈现整例、步骤和历次答复，更新日常正文、执行摘要与当次登记。
- Validation: 对照隔离四例、二十加一、T03 路径重定位衍生样本及双包测试。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261213-411-review-decisions.md)

### CR-20261212-403 - Chrome transient feedback

- Section changed: safety-and-governance
- Before: The final page state alone could mask an earlier visible error.
- After: Show the original Chrome feedback window, status and each occurrence in the daily report.
- Why: UI-TEST #114 T03
- Impact: Local Chrome exploration and offline reporting
- Validation: Controlled step, publication and report tests
- Detail record: [CR-20261212-403](../entries/2026/2026-12/CR-20261212-403-transient-feedback.md)

- [CR-20261207-101](../entries/2026/2026-12/CR-20261207-101-web-exploration.md) · Display each actor, first blockage, takeover and subsequent read in the existing offline stage report.

### CR-20261212-105 - Daily stage screenshots

- Section changed: safety-and-governance
- Before: Daily reports relied on embedded screenshot bytes.
- After: Verified originals are addressed relative to the daily report.
- Why: Preserve offline review after temporary inputs retire.
- Impact: The daily report relies on the stage image set. Historical diagnostics remain readable.
- Validation: CLI publication, local viewer, provenance and missing-image regression.
- [Detail record](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

### CR-20261212-106 - Module reports

- Section changed: safety-and-governance
- Before: Consumers assumed a stage-local report.html.
- After: Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

### CR-20261212-108 - Portable HTML

- Section changed: safety-and-governance
- Before: Daily reports depended on relative files.
- After: Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point.
- Why: UI-TEST #108 requires one offline file on explicit request.
- Impact: Original catalog, reports, attempts and archives remain unchanged.
- Validation: See #108 local results in the detail record.
- Detail record: [Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

### CR-20261212-107 - Shared reports

- Section changed: safety-and-governance
- Before: Only the first delivered case determined one directory.
- After: Resolve start modules from approved cases, create checked links and retarget them after correction.
- Why: #107 requires shared access despite out-of-order completion.
- Impact: Each stage retains one body, identity and evidence set.
- Validation: See the shared-report regression and offline receipts.
- Detail record: [Shared reports](../entries/2026/2026-12/CR-20261212-107-shared-reports.md)

### CR-20261212-404 - technical impact

- Section changed: safety-and-governance
- Before: A single receipt summary could hide contradictory replies and related failures.
- After: Show request timing, transport, receipt values and required checks on the original step.
- Why: Preserve observed evidence independently of approval and write success.
- Impact: Chrome observation, delivery and review.
- Validation: T04 controlled write cases, HTML publication and package checks.
- Detail record: [Technical impact](../entries/2026/2026-12/CR-20261212-404-technical-impact.md)

### CR-20261213-406 - Coverage and recovery

- Section changed: safety-and-governance
- Before: Readback text could conceal clipping or an unavailable observer.
- After: Separate presentation, value, coverage, image timing and read-only recovery.
- Why: A recovered result cannot replace the first check.
- Impact: Scoped Chrome plans and offline daily reports.
- Validation: Controlled checks, package validation and isolated sample comparison tracked in T06.
- Detail record: [Coverage and recovery](../entries/2026/2026-12/CR-20261213-406-coverage-recovery.md)

### CR-20261213-413 - 重发保留复核登记

- Section changed: safety-and-governance
- Before: 项目查询缺少异常复核版本，重发或登记中断可能留下旧统计。
- After: 日常报告重发时，在摘要和阶段登记保留与答复一致的版次、来源、历史摘要及统计。
- Why: UI-TEST #114 T13，N11、N12、N14、N17。
- Impact: 同一阶段的日常正文、跨模块入口和登记。原始判定与导出保留当时版本。
- Validation: 本机 T13 隔离副本、SQLite 和离线回归，见详情。
- Detail record: [CR-20261213-413](../entries/2026/2026-12/CR-20261213-413-review-catalog.md)

### CR-20261221-730 - 区分辅助图片和业务结果证据

- Section changed: safety-and-governance
- Before: 所有图片可单独支撑操作后的结论。
- After: 定位、前置、辅助及视口图片仅作辅助。
- Why: 防止缺少结果依据的确定性判定。
- Impact: 复核保留图片用途、缺口及历史原件。
- Validation: 5 项正反例与 96 项扩展回归。
- Detail record: [记录](../entries/2026/2026-12/CR-20261221-730-review-image-support.md)

### CR-20261221-731 - 区分提交前表单和提交结果

- Section changed: safety-and-governance
- Before: 单独引用提交前整页也能通过确定性结论检查。
- After: 提交前图片用于核对写前状态。判后置结果另需有效读值或图片。
- Why: 尚未派发时的画面不能单独证明提交结果。
- Impact: 不变更采集、原件、V5 和业务执行。
- Validation: 六组图像反例及对照，扩展回归 97 项。
- Detail record: [记录](../entries/2026/2026-12/CR-20261221-731-pre-submit-evidence.md)

### CR-20261222-862 - 逐项采信本次原生断言并核对封存件

- Section changed: skills/execution-report/tests/test_native_receipts.py, skills/execution-report/scripts/four_results.py, skills/execution-report/scripts/revisit_evidence.py
- Before: 12c9b5a
- After: 只有匹配本次计划、执行者、受信投影及逐项原件的读值才进入四项结果。缺项不得退回工具成功。
- Why: #117 与 #172 使用同一交付入口
- Impact: execution-report 的探索交接
- Validation: test_native_receipts.py、test_four_results.py 和 test_case_result_seal.py
- Detail record: [CR-20261222-862](../entries/2026/2026-12/CR-20261222-862-integration.md)

### CR-20261222-874 - 按原稿判断唯一必验整页是否充分

- Section changed: skills/execution-report/scripts/four_results.py, skills/execution-report/scripts/page_proof.py, skills/execution-report/tests/test_four_results.py
- Before: 12c9b5a + 1da3c13 + efd51ed
- After: 逐项读值独立保留，原时点必验整页缺失时整例不补判，排除定位视口、失配补拍或事后重访。辅助图缺口仍归入报告质量。
- Why: #165 分开核实业务事实与原图质量
- Impact: execution-report 的探索交接
- Validation: test_four_results.py、test_page_evidence.py、test_business_step.py、test_revisit.py。仅离线合成回归，分组结果见本地 checks/165
- Detail record: [CR-20261222-874](../entries/2026/2026-12/CR-20261222-874-integration.md)

### CR-20261223-965 - 核实关键图来源并隔离登录及恢复画面

- Section changed: scripts/stage_report.py, scripts/page_proof.py, scripts/business_step.py, tests/test_report_step_facts.py
- Before: fc43456，关键图优先级可能覆盖整页要求，恢复输入及认证图片存在出现在交付物中的风险。
- After: 在可证明该状态的图中选择代表图，保留辅助图索引。探索报告与复核不复制登录、恢复步骤画面。
- Why: #165 要求按原时点核实整页并隔离凭据。
- Impact: 共用截图选择与整页判据，探索的输入和交付投影。原观察和 V5 均不改写。
- Validation: 受控反例、双路离线交付和索引回归，详见 CR-20261223-965 及本机 checks/165/continue。
- Detail record: [CR-20261223-965](../entries/2026/2026-12/CR-20261223-965-picture-selection.md)

### CR-20261223-780 - 校验整页及补拍的现场复核依据

- Section changed: scripts/page_proof.py、scripts/review_repairs.py、scripts/observations.py
- Before: 现场复核标记为真值时，即使没有画面依据或现场已拒绝，也可能将其列为可用补拍。
- After: 核对记录中的时间顺序、非空画面依据和现场决定，校对回执已有的文档尺寸。缺失依据的图片保留在历史中，不自动升为必验原件或直接证明。
- Why: #163 要求核对原件适用性，不能用缺失的辅助证据否定独立事实。
- Impact: 原生探索评定、补拍选择和历史缺口核对。已有报告和写入许可不变。
- Validation: 离线复现与回归见 checks/163/final-b58740e/验收.md。新增行敏感字段扫描未命中，见同目录 scan.log。
- Detail record: [CR-20261223-780](../entries/2026/2026-12/CR-20261223-780-p1-original-review.md)

### CR-20261223-987 - 普通图逐步折叠并保留关键图与原图索引

- Section changed: 辅助图与业务证据边界
- Before: 无关键代表图时，首选普通图会移到常显区，单图步骤没有展开入口。
- After: 保留辅助图警示和缺图结论，防止将相同像素当成同一业务状态。
- Why: #165 AC1、N13 要求普通图逐步折叠。
- Impact: 两路探索的步骤展示，正式 V5 和原图归属保持原样。
- Validation: 双路线受控验证见 checks/165/fold/验收映射.md。
- Detail record: [CR-20261223-987](../entries/2026/2026-12/CR-20261223-987-fold-ordinary.md)

### CR-20261227-758 - 分列交互操作、实际工具及已核补拍

- Section changed: safety-and-governance
- Before: 末次工具与业务操作直接比较，导致多动作步骤和原生点击被误判。补图已核实仍累计首拍缺口。
- After: 交互式步骤先核对原件与路线，再按原生证据逐项判定。受控认证不替代必验项。按图像文件、回执、归属和同状态补拍链分列历史与当前缺口。
- Why: #117 v1.3 / #140 交互式步骤结果复核。
- Impact: 保留原投影，交付与登记复用同一次评估。普通包和正式 V5 沿用既有依据。
- Validation: test_interactive_assessment.py，详见单项记录。
- Detail record: [CR-20261227-758](../entries/2026/2026-12/CR-20261227-758-interactive-assessment.md)

### CR-20261228-818 - 保留负向尝试缺口和独立观察

- Section changed: safety-and-governance
- Before: 漏做负向尝试会把独立原生不符改作未判定。
- After: 分列动作是否完整、实际派发与独立观察。可靠不符优先，符合也不补过必要操作。
- Why: #140 运管端 W16 评审及 Chrome 组件复现。
- Impact: 同一原稿的预检、原生观察及报告复核，保留历史原件。
- Validation: 候选定向检查见 [变更明细](../entries/2026/2026-12/CR-20261228-818-native-observation.md)。
- Detail record: [CR-20261228-818](../entries/2026/2026-12/CR-20261228-818-native-observation.md)

### CR-20261228-821 - 验证依赖中断时的业务判定和负向尝试缺口

- Section changed: safety-and-governance
- Before: 此前交付回归缺少依赖中断，读不到可靠不符，且把负向未尝试降为一般缺口。
- After: 在两条路线上检验首发报告、原件重开与只读登记。覆盖单项不符、另项缺失、只有缺失、停止位置与原件反例。保留真实执行者和负向缺口。
- Why: #140 运管端 W17 双轴复核。
- Impact: 核查静态执行计划、实际原件与同批交付。保留既有中断和写入限制。
- Validation: 本地离线对照见[记录](../entries/2026/2026-12/CR-20261228-821-dependency-read.md)及 receipt-W18/result.md。
- Detail record: [CR-20261228-821](../entries/2026/2026-12/CR-20261228-821-dependency-read.md)
