# References and assets

## Purpose

Track changes to offline presentation and reader interaction.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-29 | CR-20261229-199 | references-and-assets | fixed | 暂缓争议保留同版独立意见 | applied |
| 2026-12-28 | CR-20261228-998 | references-and-assets | changed | 分段展示探索任务和业务原件 | applied |
| 2026-12-24 | CR-20261224-166 | references-and-assets | changed | 两路探索按需复核并保留适用意见 | applied |
| 2026-12-20 | CR-20261220-802 | references-and-assets | changed | 按业务场景区分审查字段与原件缺失 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-19 | CR-20261219-802 | references-and-assets | fixed | 说明盲评所见的实际输入及缺失含义 | applied |
| 2026-12-19 | CR-20261219-801 | references-and-assets | changed | 宽屏并列、窄屏换行、缩略图尺寸 | applied |
| 2026-12-14 | CR-20261214-539 | references-and-assets | changed | 按原步骤对照人员、反馈与离线交付 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-513 | references-and-assets | changed | 按写动作核对整页回执并保留各步可见内容 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-519 | references-and-assets | changed | 日常报告同版独立校验与逐项裁决 | applied |
| 2026-12-13 | CR-20261213-515 | references-and-assets | changed | 在执行方只读重访稳定结果并独立统计整页缺口 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-518 | references-and-assets | changed | 独立格式复核与原件修正复查 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-517 | references-and-assets | changed | 独立业务初判封存后再对照执行原判 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-516 | references-and-assets | changed | 按原时间线筛选业务步骤和查回阶段证据 | applied |


## Detailed Records

### CR-20261220-802 - 按业务场景区分审查字段与原件缺失

- Section changed: references-and-assets
- Before: 通用格式和业务复核固定要求审核人与接收人。
- After: 按用例选择对象、身份、时间和跨端结果。保留原有任务交接判据，区分不适用和缺证。
- Why: Web 探索执行一致性与阶段报告 T802
- Impact: 既有运行原件保留。隔离验证。实际项目执行、分发与安装另验。
- Validation: scenario_check.py：调整前未通过，两份指南调整后均通过。
- Detail record: [CR-20261220-802](../entries/2026/2026-12/CR-20261220-802-web-consistency.md)


### CR-20261219-802 - 优先展示业务整页，按同一步传递可核对的实际输入

- Section changed: 说明盲评所见的实际输入及缺失含义
- Before: 首张可点图片可能是定位辅助，盲评缺少业务输入，部分恢复字段未过滤。
- After: 先展示本步直接业务整页，按同一步过滤并传递业务标量。
- Why: 独立复判需要同版证据与身份边界。
- Impact: Midscene、Chrome 探索日常与离线视图及对应业务复判。
- Validation: 见明细中的离线合成复现、修复及回归。
- Detail record: [CR-20261219-802](../entries/2026/2026-12/CR-20261219-802-step-evidence.md)


### CR-20261219-801 - 在探索步骤内并排查看输入、预期、实际与截图

- Section changed: 宽屏并列、窄屏换行、缩略图尺寸
- Before: 输入数据缺少专属位置，技术信息与业务判断混排。
- After: 以同一尝试和步骤展示原始业务事实，保留证据链接和技术详情。
- Why: 工程师需要一眼对照步骤、原输入、预期、实际和现场图。
- Impact: Midscene 和 Chrome 探索的日常与离线报告。
- Validation: 见明细中的离线合成回归，现场审阅另行记录。
- Detail record: [CR-20261219-801](../entries/2026/2026-12/CR-20261219-801-business-step.md)


### CR-20261214-539 - 按原步骤对照人员、反馈与离线交付

- Section changed: references-and-assets
- Before: 盲审图片缺少所核对象，单文件自校验不能核实同版日常原件。
- After: 盲审按对象和步骤交接原值，保留已封存旧版。便携复核可在交接和收件时只读核对登记阶段的同版正文、内嵌原图、反馈和缺口。冲突按锚点报告。
- Why: Web 探索执行一致性与阶段报告 T39
- Impact: 既有运行原件保留。独立代理需另行逐图核实，不以程序比对代替。仅合成材料，真实业务、独立宿主与全局安装另验。
- Validation: test_dual_review.py 两条路线及五个反例通过。两版交接输入与 T39 运行和校验日志本机留存。
- Detail record: [CR-20261214-539](../entries/2026/2026-12/CR-20261214-539-web-consistency.md)


### CR-20261214-513 - 按写动作核对整页回执并保留各步可见内容

- Section changed: references-and-assets
- Before: 工具返回时可能尚无回执。通用图注导致跨步借图，空原因和换行改变了读者看到的内容。
- After: 使用同页被动提示、写入标记、调用及取图时点，独立保留结果。无确认时说明缺口。按动作归组并保留原图索引，跨步复用需共同状态依据。省略空原因，读值与图注保留空白并转义。历史原件及封存字段不改。
- Why: Web 探索执行一致性与阶段报告 T13
- Impact: 既有运行原件保留。仅隔离合成回归。真实执行、可读性和效果由现场另验，不改变写入许可。
- Validation: 本地 T13 集成复审 b2e08795，交互等待、投影、标准反馈、登记重开、报告重建及格式对照。见该轮实施记录与对应日志。
- Detail record: [CR-20261214-513](../entries/2026/2026-12/CR-20261214-513-web-consistency.md)


### CR-20261214-519 - 日常报告同版独立校验与逐项裁决

- Section changed: references-and-assets
- Before: 两路独立判定缺少同版展示、恢复和用户处理入口。
- After: 沿用已选套件登记、业务两轮封存、格式逐图验收与批末答复约束。原链接保存进度、覆盖、争议及答复。更正材料重新双检。
- Why: Web 探索执行一致性与阶段报告 T19
- Impact: 既有运行原件保留。程序核对同版身份和范围，实际独立上下文及其操作仍须宿主核验。无业务重放或安装。
- 实查补验：复判保留待审依据，必验通过与最终暂缓分列，核对执行原件与报告索引。
- Validation: test_dual_review.py 及 T19 的实现与回归记录。先复现两处缺失，另查出显式纠正误失败后统计未变，修复后五项通过。
- Detail record: [CR-20261214-519](../entries/2026/2026-12/CR-20261214-519-web-consistency.md)

### CR-20261213-515 - 在执行方只读重访稳定结果并独立统计整页缺口

- Section changed: references-and-assets
- Before: 离页前可保留稳定状态，但无法关联新图，唯一必验整页缺失时可能误计通过。
- After: 在原许可下分路线验证标准来源、原页面、对象、版本与稳定结果，采集时重新核对，回执只追加。报告读取补拍原件，保留原缺口并分开列出业务和页面质量。
- Why: Web 探索执行一致性与阶段报告 T15
- Impact: 既有运行原件保留。本机候选。宿主负责核准当前身份、只读重访许可和实际画面。未执行外部模型或全局安装。
- Validation: revisit.test.cjs、test_original_page.py、test_revisit.py 和本机隔离演练见 T15 验收。
- 同版复核用原请求和采集回执核对补拍。历史无图关系须单列，保留被拒原件和未补缺口。
- Detail record: [CR-20261213-515](../entries/2026/2026-12/CR-20261213-515-web-consistency.md)


### CR-20261213-518 - 独立格式复核与原件修正复查\n\n- Follow-up: 实际审阅任务随清单提供，原文件与放大查看器各自记录头尾内容。未核实的图片不计作通过，保留旧意见。

- Section changed: references-and-assets
- Before: 业务交接已绑定版本，但没有实际页面和原图的独立格式交接、受影响范围及修正复查。
- After: 交付时向独立格式代理提供同版正文、摘要、时间线和原图索引。按每个锚点核对原序与覆盖，区分呈现问题、原件缺口和未查。仅对原件可核对的呈现意见重新生成离线副本，关联前版意见并重新复核。
- Why: Web 探索执行一致性与阶段报告 T18
- Impact: 既有运行原件保留。宿主负责真实身份、权限和独立调度。程序验证交接、覆盖及版本，不自行证明看图或判读正确。未授权业务操作、模型调用或全局安装。
- Validation: test_appearance_review.py、业务复判、页面整图和时间线隔离回归，真实交付复核按 T18 分票记录。
- Detail record: [CR-20261213-518](../entries/2026/2026-12/CR-20261213-518-web-consistency.md)


### CR-20261213-517 - 独立业务初判封存后再对照执行原判

- Section changed: references-and-assets
- Before: 统一报告可读，但交付正文、摘要和执行原件都含原判，缺少只读独立判断和同版交回的接口。
- After: 统一生成器返回版本，证据索引保存最小事实和原判。首轮只投影原预期、身份时点、回读、自然响应及改名原图。按步骤和整例核对依据后封存原始意见，仅向同一代理释放对照，复查版本、原图、尝试、覆盖与同一意见。旧意见不能覆盖现版。 盲审按白名单补齐两路线的交互事实，展示和修图复核共用批次标记校验。 首轮按原序号补齐迟到事件关联的只读请求，去重并保留响应与终态时点。 盲审单列明确未派发写动作的匹配请求，保留时点和原序号。
- Why: Web 探索执行一致性与阶段报告 T17
- Impact: 既有运行原件保留。程序校验绑定和覆盖。宿主负责独立调度、权限、范围和真实回传，不据本地摘要认证身份。未调用客户系统或外部模型，双检汇总与安装资格另验。
- Validation: test_business_review.py、test_timeline.py 及统一交付回归。独立上下文用五例隔离样本实查十个锚点，两项相反差异、两项一致和一项缺证。见 T17 本地分票记录。
- Detail record: [CR-20261213-517](../entries/2026/2026-12/CR-20261213-517-web-consistency.md)


### CR-20261213-516 - 按原时间线筛选业务步骤和查回阶段证据

- Section changed: references-and-assets
- Before: 用例分段展示会把接续步骤排在关联审批之前，无法按原顺序筛选，缺少统一的待校验与来源概览。
- After: 从同一批次索引核对原步骤与尝试。按实际序号渲染唯一正文，保留调用、返回、未执行项及历史缺口。离线切换用例和尝试，问题跳转自动显示目标。原件区保留停点、版本与步骤入口。
- Why: Web 探索执行一致性与阶段报告 T16
- Impact: 既有运行原件保留。本地隔离证据。实际双路线、两项独立校验与安装另验。
- Validation: test_timeline 通过。标准交付离线检查覆盖完整与中断批次、历史无回执、窄屏和跨例跳转。另运行原报告、复核、登记及监测回归。
- Detail record: [CR-20261213-516](../entries/2026/2026-12/CR-20261213-516-web-consistency.md)

### CR-20261221-730 - 区分辅助图片和业务结果证据

- Section changed: references-and-assets
- Before: 所有图片可单独支撑操作后的结论。
- After: 定位、前置、辅助及视口图片仅作辅助。
- Why: 防止缺少结果依据的确定性判定。
- Impact: 复核保留图片用途、缺口及历史原件。
- Validation: 5 项正反例与 96 项扩展回归。
- Detail record: [记录](../entries/2026/2026-12/CR-20261221-730-review-image-support.md)

### CR-20261221-731 - 区分提交前表单和提交结果

- Section changed: references-and-assets
- Before: 单独引用提交前整页也能通过确定性结论检查。
- After: 提交前图片用于核对写前状态。判后置结果另需有效读值或图片。
- Why: 尚未派发时的画面不能单独证明提交结果。
- Impact: 不变更采集、原件、V5 和业务执行。
- Validation: 六组图像反例及对照，扩展回归 97 项。
- Detail record: [记录](../entries/2026/2026-12/CR-20261221-731-pre-submit-evidence.md)

### CR-20261224-166 - 两路探索按需复核并保留适用意见

- Section changed: references-and-assets
- Before: 探索原先默认等待双检，调整局部预期后整批意见失效。原生断言实测值未进入盲判材料。
- After: 按实际请求登记并核对独立意见。观点分歧提交用户，不能自行改变业务或 V5。按尝试、步骤、图、预期及裁决比较原件范围，只复查失效项与其整例结论。正式重建仍独立双检。
- Why: 联合规格 v1.3 N16 与 N17
- Impact: 探索报告的复核、收件和下游查询
- Validation: 见 #166 的受控回归与候选包检查
- Detail record: [CR-20261224-166](../entries/2026/2026-12/CR-20261224-166-review-scope.md)

### CR-20261228-998 - 分段展示探索任务和业务原件

- Section changed: references-and-assets
- Before: 首屏原来只列运行统计，接续任务的原判、停点与原件需要另行查找。
- After: 统一首屏分列本段四项与任务进度。正文展示临场补读，分段来源列原步骤、计划、登记和读值原件。离线副本保留归属。
- Why: #198，H21 与 W033。
- Impact: 沿用各段登记，不合并运行，不重做页面操作。
- Validation: 两路隔离回执、封存副本与离线导出，详见本条记录。
- Detail record: [CR-20261228-998](../entries/2026/2026-12/CR-20261228-998-stage-lineage.md)

### CR-20261229-199 - 暂缓争议保留同版独立意见

- Section changed: references-and-assets
- Before: 所有暂缓答复都改动材料版本和受影响步骤，已收意见显示为缺失。
- After: 只排除未改判的暂缓，答复、争议及原意见可查。旧版只读核对完整答复和原版材料。
- Why: #199，N17 及报告需求 R22。
- Impact: 继续显示待审，不重复发起复核。真实裁决和证据变动仍需按范围复查。
- Validation: test_dual_review.py 的正式、探索和历史受控样本。详见本条记录。
- Detail record: [CR-20261229-199](../entries/2026/2026-12/CR-20261229-199-deferred-review.md)
