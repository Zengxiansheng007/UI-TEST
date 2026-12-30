# Core Skill

## Purpose

Track offline report selection instructions.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-28 | CR-20261228-998 | core-skill-md | changed | 分段展示探索任务和业务原件 | applied |
| 2026-12-24 | CR-20261224-166 | core-skill-md | changed | 两路探索按需复核并保留适用意见 | applied |
| 2026-12-23 | CR-20261223-865 | core-skill-md | fixed | 按实际影响汇总四项判定 | applied |
| 2026-12-23 | CR-20261223-987 | core-skill-md | fixed | 说明单图也折叠以及从页首查关键图的路径 | applied |
| 2026-12-19 | CR-20261219-802 | core-skill-md | fixed | 业务整页与辅助图的区别 | applied |
| 2026-12-19 | CR-20261219-801 | core-skill-md | changed | 报告阅读与缺失数据解释 | applied |
| 2026-12-14 | CR-20261214-539 | core-skill-md | changed | 按原步骤对照人员、反馈与离线交付 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-520 | core-skill-md | changed | 同一运行的日常重建、离线复核与原件查回 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-519 | core-skill-md | changed | 日常报告同版独立校验与逐项裁决 | applied |
| 2026-12-13 | CR-20261213-515 | core-skill-md | changed | 在执行方只读重访稳定结果并独立统计整页缺口 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-518 | core-skill-md | changed | 独立格式复核与原件修正复查 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-509 | core-skill-md | changed | 两条探索路线按批复核与限定引用 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-517 | core-skill-md | changed | 独立业务初判封存后再对照执行原判 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-516 | core-skill-md | changed | 按原时间线筛选业务步骤和查回阶段证据 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-503 | core-skill-md | changed | 交互式 Chrome 步骤沿用标准执行和来源核对 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-501 | core-skill-md | fixed | 按原用例核实双通道监测与缺口 | validated |
| 2026-12-13 | CR-20261213-410 | core-skill-md | changed | 混批首版与原步骤 | validated |

- 2026-12-12 · CR-20261212-403 · Chrome transient feedback · changed · applied

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-411 | core-skill-md | changed | 按明确的用户答复记录裁决与改判，核对当前结论。 | validated |
| 2026-12-12 | CR-20261212-101 | Chrome progress and failed expectations | changed | Show completion independently of final passes and preserve each attempt and difference in the offline report. | applied |

- [CR-20261212-108 · Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

- [CR-20261212-107 · Shared reports](../entries/2026/2026-12/CR-20261212-107-shared-reports.md)

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- [CR-20261212-105 · Daily stage screenshots](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

The formal stage reader accepts the original journal path and batch ID.


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-811 | core-skill-md | changed | 探索报告按原稿与读值给出四项结论 | applied |

## Detailed Records

### CR-20261219-802 - 优先展示业务整页，按同一步传递可核对的实际输入

- Section changed: 业务整页与辅助图的区别
- Before: 首张可点图片可能是定位辅助，盲评缺少业务输入，部分恢复字段未过滤。
- After: 先展示本步直接业务整页，按同一步过滤并传递业务标量。
- Why: 独立复判需要同版证据与身份边界。
- Impact: Midscene、Chrome 探索日常与离线视图及对应业务复判。
- Validation: 见明细中的离线合成复现、修复及回归。
- Detail record: [CR-20261219-802](../entries/2026/2026-12/CR-20261219-802-step-evidence.md)


### CR-20261219-801 - 在探索步骤内并排查看输入、预期、实际与截图

- Section changed: 报告阅读与缺失数据解释
- Before: 输入数据缺少专属位置，技术信息与业务判断混排。
- After: 以同一尝试和步骤展示原始业务事实，保留证据链接和技术详情。
- Why: 工程师需要一眼对照步骤、原输入、预期、实际和现场图。
- Impact: Midscene 和 Chrome 探索的日常与离线报告。
- Validation: 见明细中的离线合成回归，现场审阅另行记录。
- Detail record: [CR-20261219-801](../entries/2026/2026-12/CR-20261219-801-business-step.md)


### CR-20261214-539 - 按原步骤对照人员、反馈与离线交付

- Section changed: core-skill-md
- Before: 盲审图片缺少所核对象，单文件自校验不能核实同版日常原件。
- After: 盲审按对象和步骤交接原值，保留已封存旧版。便携复核可在交接和收件时只读核对登记阶段的同版正文、内嵌原图、反馈和缺口。冲突按锚点报告。
- Why: Web 探索执行一致性与阶段报告 T39
- Impact: 既有运行原件保留。独立代理需另行逐图核实，不以程序比对代替。仅合成材料，真实业务、独立宿主与全局安装另验。
- Validation: test_dual_review.py 两条路线及五个反例通过。两版交接输入与 T39 运行和校验日志本机留存。
- Detail record: [CR-20261214-539](../entries/2026/2026-12/CR-20261214-539-web-consistency.md)


### CR-20261214-520 - 同一运行的日常重建、离线复核与原件查回

- Section changed: core-skill-md
- Before: 补拍、历史摘要及搬移图片缺少同链接重建和单文件独立校验。
- After: 核对原运行、回执和原图。重建保留旧版及决定，预期修订单列。按同版复用业务意见，导出件独立核验。
- Why: Web 探索执行一致性与阶段报告 T20
- Impact: 既有运行原件保留。只在本地合成副本验证。真实审阅、授权和安装由宿主独立核实。
- Validation: test_report_lifecycle.py、test_portable_report.py；本机隔离样本核对历史摘要、补拍与负例。
- Detail record: [CR-20261214-520](../entries/2026/2026-12/CR-20261214-520-web-consistency.md)


### CR-20261214-519 - 日常报告同版独立校验与逐项裁决

- Section changed: core-skill-md
- Before: 两路独立判定缺少同版展示、恢复和用户处理入口。
- After: 沿用已选套件登记、业务两轮封存、格式逐图验收与批末答复约束。原链接保存进度、覆盖、争议及答复。更正材料重新双检。
- Why: Web 探索执行一致性与阶段报告 T19
- Impact: 既有运行原件保留。程序核对同版身份和范围，实际独立上下文及其操作仍须宿主核验。无业务重放或安装。
- Validation: test_dual_review.py 及 T19 的实现与回归记录。先复现两处缺失，另查出显式纠正误失败后统计未变，修复后五项通过。
- Detail record: [CR-20261214-519](../entries/2026/2026-12/CR-20261214-519-web-consistency.md)

### CR-20261213-515 - 在执行方只读重访稳定结果并独立统计整页缺口

- Section changed: core-skill-md
- Before: 离页前可保留稳定状态，但无法关联新图，唯一必验整页缺失时可能误计通过。
- After: 在原许可下分路线验证标准来源、原页面、对象、版本与稳定结果，采集时重新核对，回执只追加。报告读取补拍原件，保留原缺口并分开列出业务和页面质量。
- Why: Web 探索执行一致性与阶段报告 T15
- Impact: 既有运行原件保留。本机候选。宿主负责核准当前身份、只读重访许可和实际画面。未执行外部模型或全局安装。
- Validation: revisit.test.cjs、test_original_page.py、test_revisit.py 和本机隔离演练见 T15 验收。
- 同版复核用原请求和采集回执核对补拍。历史无图关系须单列，保留被拒原件和未补缺口。
- Detail record: [CR-20261213-515](../entries/2026/2026-12/CR-20261213-515-web-consistency.md)


### CR-20261213-518 - 独立格式复核与原件修正复查\n\n- Follow-up: 实际审阅任务随清单提供，原文件与放大查看器各自记录头尾内容。未核实的图片不计作通过，保留旧意见。

- Section changed: core-skill-md
- Before: 业务交接已绑定版本，但没有实际页面和原图的独立格式交接、受影响范围及修正复查。
- After: 交付时向独立格式代理提供同版正文、摘要、时间线和原图索引。按每个锚点核对原序与覆盖，区分呈现问题、原件缺口和未查。仅对原件可核对的呈现意见重新生成离线副本，关联前版意见并重新复核。
- Why: Web 探索执行一致性与阶段报告 T18
- Impact: 既有运行原件保留。宿主负责真实身份、权限和独立调度。程序验证交接、覆盖及版本，不自行证明看图或判读正确。未授权业务操作、模型调用或全局安装。
- Validation: test_appearance_review.py、业务复判、页面整图和时间线隔离回归，真实交付复核按 T18 分票记录。
- Detail record: [CR-20261213-518](../entries/2026/2026-12/CR-20261213-518-web-consistency.md)


### CR-20261213-509 - 两条探索路线按批复核与限定引用

- Section changed: core-skill-md
- Before: Chrome 独有的阶段查回导致 Midscene 待审组无法通过已登记报告、项目和主入口查回。原引用未核对回读冲突。
- After: 依登记身份定位本批，重放逐次答复和有效统计，按原件与当前报告版本刷新。仅明确记住且环境、预期、证据均相符时提供跨批参考。
- Why: Web 探索执行一致性与阶段报告 T09
- Impact: 既有运行原件保留。仅隔离合成输入，未接入客户业务或安装到全局。
- Validation: T09/实现与回归.md。双路线四例、单例多项、重开、目录查回、跨批正反例及报告版本。
- Detail record: [CR-20261213-509](../entries/2026/2026-12/CR-20261213-509-web-consistency.md)


### CR-20261213-517 - 独立业务初判封存后再对照执行原判

- Section changed: core-skill-md
- Before: 统一报告可读，但交付正文、摘要和执行原件都含原判，缺少只读独立判断和同版交回的接口。
- After: 统一生成器返回版本，证据索引保存最小事实和原判。首轮只投影原预期、身份时点、回读、自然响应及改名原图。按步骤和整例核对依据后封存原始意见，仅向同一代理释放对照，复查版本、原图、尝试、覆盖与同一意见。旧意见不能覆盖现版。
- Why: Web 探索执行一致性与阶段报告 T17
- Impact: 既有运行原件保留。程序校验绑定和覆盖。宿主负责独立调度、权限、范围和真实回传，不据本地摘要认证身份。未调用客户系统或外部模型，双检汇总与安装资格另验。
- Validation: test_business_review.py、test_timeline.py 及统一交付回归。独立上下文用五例隔离样本实查十个锚点，两项相反差异、两项一致和一项缺证。见 T17 本地分票记录。
- Detail record: [CR-20261213-517](../entries/2026/2026-12/CR-20261213-517-web-consistency.md)


### CR-20261213-516 - 按原时间线筛选业务步骤和查回阶段证据

- Section changed: core-skill-md
- Before: 用例分段展示会把接续步骤排在关联审批之前，无法按原顺序筛选，缺少统一的待校验与来源概览。
- After: 从同一批次索引核对原步骤与尝试。按实际序号渲染唯一正文，保留调用、返回、未执行项及历史缺口。离线切换用例和尝试，问题跳转自动显示目标。原件区保留停点、版本与步骤入口。
- Why: Web 探索执行一致性与阶段报告 T16
- Impact: 既有运行原件保留。本地隔离证据。实际双路线、两项独立校验与安装另验。
- Validation: test_timeline 通过。标准交付离线检查覆盖完整与中断批次、历史无回执、窄屏和跨例跳转。另运行原报告、复核、登记及监测回归。
- Detail record: [CR-20261213-516](../entries/2026/2026-12/CR-20261213-516-web-consistency.md)


### CR-20261213-503 - 交互式 Chrome 步骤沿用标准执行和来源核对

- Section changed: core-skill-md
- Before: 动态选择未接入原步骤执行。再次整理的观察材料可凭自述获得标准监测标记。
- After: 主入口与独立入口使用当前官方快照选择、同页复核和原动作监测。按本轮计划及每步执行摘要核对采集来源，报告重建复核封存投影。人工与缺口另列。
- Why: Web 探索执行一致性与阶段报告 T03
- Impact: 既有运行原件保留。本机一致性检查。正式工具联验按所用提交单列。未证明宿主防篡改或安装状态。
- Validation: T03/实现与回归.md，interactive.test.cjs、test_interactive.py、test_delivery_origin.py 和分票验证日志
- Detail record: [CR-20261213-503](../entries/2026/2026-12/CR-20261213-503-web-consistency.md)


### CR-20261213-410 - 混批首版与原步骤

- Section changed: core-skill-md
- Before: 首版缺少待审与风险汇总。
- After: 首次交付和复核共用原件判定。按用例与分支核对完整、中断、未启动和最终通过数，从待审组及各类问题进入对应尝试的原步骤。保留原始图片或缺图原因。
- Why: 同一批次需要区分实际进度和最终通过。
- Impact: Chrome 探索首版及其复核交接。
- Validation: 受控混批及主入口回归，详见记录。
- Detail record: [CR-20261213-410](../entries/2026/2026-12/CR-20261213-410-mixed-batch.md)

### CR-20261213-411 - 更新原阶段报告的复核结论

- Section changed: core-skill-md
- Before: 仅可读取额外异常的初判。
- After: 按明确的用户答复记录裁决与改判，核对当前结论。
- Why: UI-TEST #114 T11 及 Q008。
- Impact: 从封存原件和本批有效答复呈现整例、步骤和历次答复，更新日常正文、执行摘要与当次登记。
- Validation: 对照隔离四例、二十加一、T03 路径重定位衍生样本及双包测试。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261213-411-review-decisions.md)

### CR-20261212-403 - Chrome transient feedback

- Section changed: core-skill-md
- Before: The final page state alone could mask an earlier visible error.
- After: Show the original Chrome feedback window, status and each occurrence in the daily report.
- Why: UI-TEST #114 T03
- Impact: Local Chrome exploration and offline reporting
- Validation: Controlled step, publication and report tests
- Detail record: [CR-20261212-403](../entries/2026/2026-12/CR-20261212-403-transient-feedback.md)

### CR-20261212-101 - Chrome progress and failed expectations

- Section changed · core-skill-md
- Before · A failed intermediate expectation prevented delivery of later checks.
- After · Show completion independently of final passes and preserve each attempt and difference in the offline report.
- Why · UI-TEST #114 T01 requires independent progress and result evidence.
- Impact · The Chrome case maintains its existing formal review boundary.
- Validation · Controlled adapter, publication and report regressions.
- Detail record · [Chrome progress and failed expectations](../entries/2026/2026-12/CR-20261212-101-chrome-read-progress.md)

- [CR-20261127-079 · Offline batch report](../entries/2026/2026-11/CR-20261127-079-batch-reader.md)

### CR-20261212-105 - Daily stage screenshots

- Section changed: core-skill-md
- Before: Daily reports relied on embedded screenshot bytes.
- After: Verified originals are addressed relative to the daily report.
- Why: Preserve offline review after temporary inputs retire.
- Impact: The daily report relies on the stage image set. Historical diagnostics remain readable.
- Validation: CLI publication, local viewer, provenance and missing-image regression.
- [Detail record](../entries/2026/2026-12/CR-20261212-105-daily-images.md)

### CR-20261212-106 - Module reports

- Section changed: core-skill-md
- Before: Consumers assumed a stage-local report.html.
- After: Resolve one report path from the first business case. Keep the summary, image index and originals in the stage folder. Check the new report and every available image before switching the registration.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

### CR-20261212-108 - Portable HTML

- Section changed: core-skill-md
- Before: Daily reports depended on relative files.
- After: Export only indexed, digest-checked daily screenshots in the original stage layout. Identify gaps by step and capture point.
- Why: UI-TEST #108 requires one offline file on explicit request.
- Impact: Original catalog, reports, attempts and archives remain unchanged.
- Validation: See #108 local results in the detail record.
- Detail record: [Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

### CR-20261212-107 - Shared reports

- Section changed: core-skill-md
- Before: Only the first delivered case determined one directory.
- After: Resolve start modules from approved cases, create checked links and retarget them after correction.
- Why: #107 requires shared access despite out-of-order completion.
- Impact: Each stage retains one body, identity and evidence set.
- Validation: See the shared-report regression and offline receipts.
- Detail record: [Shared reports](../entries/2026/2026-12/CR-20261212-107-shared-reports.md)

### CR-20261213-501 - 按原用例核实双通道监测与缺口

- Section changed: core-skill-md
- Before: 计划缺省与无回执都可能被判为无异常。
- After: 按获准原件校验必验范围，分列两通道来源、已知事件和缺口。
- Why: 区分零事件、未观察及整理材料。
- Impact: Chrome 探索及统一报告，保留封存原件。
- Validation: T01 合成样本、首份报告、历史只读与定向回归。
- Detail record: [CR-20261213-501](../entries/2026/2026-12/CR-20261213-501-monitoring.md)

### CR-20261222-811 - 探索报告按原稿与读值给出四项结论

- Section changed: SKILL.md、four_results.py、observations.py、stage_report.py、acceptance.py、review_report.py、__init__.py、tests/test_four_results.py
- Before: b051af3
- After: 对 v1.3 原稿分列执行进度、业务结果、异常与复核、证据质量。原步骤与每次尝试保留可核来源，漏验为未判定，已证不符优先。
- Why: #158 统一报告与登记中的四项判定
- Impact: execution-report 的探索交接
- Validation: pytest skills/execution-report/tests/test_four_results.py 及本包变更记录校验
- Detail record: [CR-20261222-811](../entries/2026/2026-12/CR-20261222-811-integration.md)

- Q5 复核补充 · 正文按步骤就近展示原稿业务项与观察，技术依据折叠，分别保留视口和整页图片缺口。

### CR-20261223-987 - 普通图逐步折叠并保留关键图与原图索引

- Section changed: SKILL.md · 核对探索报告中的业务步骤
- Before: 无关键代表图时，首选普通图会移到常显区，单图步骤没有展开入口。
- After: 说明单图也折叠以及从页首查关键图的路径。
- Why: #165 AC1、N13 要求普通图逐步折叠。
- Impact: 两路探索的步骤展示，正式 V5 和原图归属保持原样。
- Validation: 双路线受控验证见 checks/165/fold/验收映射.md。
- Detail record: [CR-20261223-987](../entries/2026/2026-12/CR-20261223-987-fold-ordinary.md)

### CR-20261223-865 - 按实际影响汇总四项判定

- Section changed: SKILL.md, scripts/__init__.py, scripts/acceptance.py, scripts/four_results.py, scripts/review_report.py, scripts/stage_report.py
- Before: 辅助图缺失只统计到步骤，历史通过用语与业务判定混用。
- After: 按原例和分支统计完成及业务结果，另列待审组、发生次数、额外缺陷、辅助图和写入风险。保留初判并为每次裁决链接原步骤。
- Why: #164 要求同一批次可由原件复算两类统计，裁决与写入许可分开。
- Impact: 本套件 Midscene 和 Chrome 的探索交付。旧批保留原判。
- Validation: 入口与原件回归见 checks/164/implementation/entry.log、four.log。严格校验见 strict-execution-report.log。
- Detail record: [CR-20261223-865](../entries/2026/2026-12/CR-20261223-865-batch-decisions.md)

### CR-20261224-166 - 两路探索按需复核并保留适用意见

- Section changed: core-skill-md
- Before: 探索原先默认等待双检，调整局部预期后整批意见失效。原生断言实测值未进入盲判材料。
- After: 按实际请求登记并核对独立意见。观点分歧提交用户，不能自行改变业务或 V5。按尝试、步骤、图、预期及裁决比较原件范围，只复查失效项与其整例结论。正式重建仍独立双检。
- Why: 联合规格 v1.3 N16 与 N17
- Impact: 探索报告的复核、收件和下游查询
- Validation: 见 #166 的受控回归与候选包检查
- Detail record: [CR-20261224-166](../entries/2026/2026-12/CR-20261224-166-review-scope.md)

### CR-20261224-271 - 探索首发核对原计划，导出保留有效业务意见

- Section changed: core-skill-md
- Before: Midscene 交互计划缺少首发绑定，单文件遇到原缺图会丢失有效意见。
- After: 交付两路探索时，按当批计划摘要和每次尝试身份核对原计划。已有登记明确缺绑定时保留缺口，禁止按当前版本回填。导出仅沿用同版、无未决分歧的有效业务复判。执行时未取图、归档原图遗失、导出时丢图和内容不符分别标明。业务意见仅针对日常版原材料，导出件需独立核图及布局。
- Why: #117 v1.3，#167 对当时版本、有效意见和历史原件的要求。
- Impact: 影响本套件内的探索交付、查询与归档核验，不改变执行权限。
- Validation: checks/167/implementation 下的 green-copy.txt、green-loss.txt 和 execution-report-strict.txt
- Detail record: [CR-20261224-271](../entries/2026/2026-12/CR-20261224-271-stage-delivery.md)

### CR-20261228-998 - 分段展示探索任务和业务原件

- Section changed: core-skill-md
- Before: 首屏原来只列运行统计，接续任务的原判、停点与原件需要另行查找。
- After: 统一首屏分列本段四项与任务进度。正文展示临场补读，分段来源列原步骤、计划、登记和读值原件。离线副本保留归属。
- Why: #198，H21 与 W033。
- Impact: 沿用各段登记，不合并运行，不重做页面操作。
- Validation: 两路隔离回执、封存副本与离线导出，详见本条记录。
- Detail record: [CR-20261228-998](../entries/2026/2026-12/CR-20261228-998-stage-lineage.md)
