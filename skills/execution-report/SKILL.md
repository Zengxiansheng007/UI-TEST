---
name: execution-report
description: Use when exporting a requested standalone HTML from a registered daily report or rebuilding an offline stage report from Chrome or Midscene observations, a published Playwright dispatch batch, or a sealed standalone pytest session with its original attempts and screenshots.
---

# Rebuild a stage report

Open the scripts directory of the selected main UI-Test Skill and run `python ui_test_suite.py --suite <ui-test> execution-report --observations <observations.json> --output <new-directory>` for exploration.

For a dispatched Playwright stage, use `execution-report --task-ref <original-dispatch-journal> --batch-ref <batch-id> --output <new-directory>`. Keep the journal at its original path and retain the published stage record, all referenced sessions, terminal receipts, V5 and evidence. Select an output outside the original project. This command reassembles every journal row in order under the published PB stage ID.

For a standalone pytest session, use `execution-report --session <evidence/sessions/SESSION-…json> --output <new-directory>`. This selects exactly that session. Ask for the source and batch ID if several stages match.

The [report reader](scripts/__init__.py) loads the producer for the selected input. Both stages use the [shared stage renderer](scripts/stage_report.py).

## Daily images

Keep the published report with its stage evidence. Open it offline at the returned path. Do not distribute a detached HTML as a self-contained report. Ordinary images expand within each step. Key states remain visible and alternate captures remain available through the evidence index.

The [daily image resolver](scripts/daily_images.py) reuses durable originals in the owning stage. Mark a short-lived capture with `temporary: true` or its known `expires_at`. The resolver preserves temporary, external, cross-volume and approved embedded pixels in `review-images/` before publication. Check `images` in the index for the original reference, owner, step, SHA-256 and HTML-relative URL or the missing reason. Keep the original capture identities and masking. Never substitute pixels or a new browser run.

## Validation

When reading Chrome coverage, keep the original execution and projection digests with the batch. The [observation reader](scripts/observations.py) separates an unverified import from a standard observation. For an interactive step inspect both the choice and the fresh dispatched target alongside the same-page result. An edited summary or copied source label cannot establish coverage.

Read the returned HTML, execution summary and evidence index. Verify the stage ID, case identities and recorded attempts against the supplied original. For Chrome, compare completed cases and final passes with the original attempts and check each display difference, continuation basis and stop. Keep unstarted plans separate from attempts. On Chrome, check page feedback and technical coverage separately for each attempted step. Compare zero events, gaps and known events against the original requirement. Exclude references and unexecuted steps. Preserve the stated origin of manual and conflicting materials. A later screenshot does not prove an earlier transient message. For versioned exploration, count required business facts separately from unresolved reviews. Only compare legacy final passes against their own version. Return those three artifacts and finish.

## Safety and escalation

For missing, ambiguous or conflicting inputs, return the diagnostic and request the named original or selected installation. The output directory must be new. An offline rebuild consumes recorded evidence and performs no business actions.

## 发布和更正日常报告

实际阶段收尾（含受阻、失败、未知）交付一次 `report_url`。正文位于所选产品的 `report/<业务起步模块>/日期-主题-阶段-短号.html`，摘要、证据索引、原图及 `stage.json` 保持在原阶段。用 `stage.json` 的 `report_ref` 相对产品根目录找到正文，按正文目录解析图片，按原阶段解析证据。引用历史资料或 P1 全覆盖时仅交回原链接。

产品不明时保留观察原件、封存会话或派发日志，先问所属产品。本次任务的产品根目录可提供 UTF-8 无 BOM 的 `report-owner.json`，按批准的业务信息填写。单一主题可用 `{"start_module":"消息管理","topic":"发送消息"}`。逐例指定时用 `{"cases":[{"case_id":"A","branch_id":"main","start_module":"消息管理","topic":"发送消息"}]}`。探索用例也可直接声明这两个字段。首例的起步模块决定归属，不从公共登录、菜单路径或结果页推断。缺失和冲突都先在“待归类”交付，报告说明原因。

确认模块后执行 `python ui_test_suite.py --suite <ui-test> execution-report --stage-record <原运行目录/stage.json> --start-module 消息管理`。按[归属核验](scripts/module_report.py)检查阶段、摘要、图片及正文，成功后切换原记录、刷新项目目录并为旧链接保留跳转。切换中断可重发同一更正命令。正文或图片冲突先核实原件。历史同名报告、缺件及脚本通过原登记或已配置的历史目录查询，保持原位。显式离线重建和历史诊断输出不增项目登记。

## 核对人工复核

Midscene 和 Chrome 探索在原阶段通过 $review 记录答复。复核后从同一日常链接核对原始回读、步骤的原判与当前判断、历次答复、整例结果和有效统计。按 stage.json 的 anomaly_review.revision、summary 与 execution-summary.json 对照。状态未同步时回到原运行复核入口，不把旧快照当成当前结论。已有便携副本保持原时点，不通过改写 observations.json 更新结论。离线重建已登记探索时同时核实同批答复和有效统计。改判后按新 review_version 核对失效范围，保留未受影响的意见。

## 跨模块批次

在获准清单中逐例核对业务起步模块。按用例和分支提供归属，例如 `{"cases":[{"case_id":"A","branch_id":"main","start_module":"消息管理"},{"case_id":"B","branch_id":"main","start_module":"公告管理"}]}`。先完成的用例和失败顺序均不改变首例归属。首例待归类期间，仍可从其他已确认模块打开报告。

交付原阶段的唯一 `report_ref`。其余模块目录下的 HTML 是相对跳转，禁用脚本时点击文中链接。按产品根目录解析 `report_owner.entry_refs`。更正后重新打开各入口，核对同一阶段号、用例及末尾的版本、尝试和证据索引。仅依据登记的来源查回探索，有多次关联正式执行时从探索末尾进入项目目录。保留独立执行和来源未知的原标记。入口内容冲突时核实原件后再重试，保留无关历史文件。

## 按需打包单文件报告

仅在用户明确要求携带一份报告时，按日常链接与项目登记的 `report_ref` 核定唯一原阶段。无法确定时先请用户选定。使用所选主套件的脚本运行 `python ui_test_suite.py --suite <ui-test> execution-report --stage-record <原阶段/stage.json> --portable <项目外已有目录/审阅.html>`。目标使用新的本地 HTML 文件，同内容可重复导出，异名阶段或内容有变时另选文件名。核对返回的 `missing` 和 HTML 中每一处缺图，再交付单文件链接。额外材料仅按点名和授权另行处理。

[导出器](scripts/portable_report.py)只读当前登记的日常正文、图片索引和阶段内审阅图。正文、索引或身份冲突时保留原件，先核对登记。执行时缺图、导出时丢图或内容不符时交付标有“证据不全”的副本，保留原结果和各次尝试。单文件可在空目录离线展开普通图、核对关键图及索引图，放大后按 Esc 返回。单文件不替代正式归档、原图和日常登记，不触发业务操作。

### 混批首版与原步骤

首次交付和复核共用原件判定。按用例与分支去重，从待审组及各类问题进入对应尝试的原步骤。v1.3 分列完成比例、中断、未启动、业务通过、失败、未判定、异常组和次数、额外缺陷、辅助图待补张数及写入风险。对照初判与本版有效答复，旧版最终通过数只留作原版本对照。保留原始图片或缺图原因。 交付中断时仅核对本批原件后重发，禁止重新派发。

### 核对探索报告中的业务步骤

从「步骤记录」进入原步骤。Midscene 和 Chrome 探索按[业务视图](scripts/business_step.py)核对使用数据、预期结果、实际结果与业务截图。按屏宽自动换行，点击原步骤缩略图放大，展开「执行、回读与监测详情」核实执行人、回执及异常原判。实际结果和页面回读分开核对，截图不能补作回读。写入结果未知时不得重新提交。

从页首跳转到关键步骤，直接核对写入前后、决定结论的只读状态、失败或未知现场和作者注明理由的关键图。普通图按步骤独立折叠，只有一张时也需展开。无关键代表图时，展开后优先查看本步直接业务整页。操作前的定位图和辅助视口图不能证明本步结果。按原图索引核对各次采集及缺图说明。盲评按实际步骤传递获准的业务输入，保留业务显示名，排除登录、恢复和其他凭据字段。没有授权的值不得补录。

观察原件在执行步骤中可记录 `business_data`，只允许经授权展示的实际业务字段名与字符串、布尔或有限数值。空对象表示确认无输入，缺此字段标为未采集。不得填入账号、凭据、完整请求或计划值。登录步骤仅提示使用受控账号。未执行计划只展示计划预期、停点与未执行状态，引用和记录缺失另列。离线重建不补填原件。正式 Playwright 仍依据原 V5。

### 核对实际顺序与证据来源

先看[验收概览](scripts/acceptance.py)。分别核对执行完整度、步骤原判、整例结果、写入未知、待确认和双通道缺口。校验状态待定时不得据此宣称独立校验通过。整理材料或历史缺回执只保留原判与缺口，不能记成自动检出。

有批次时间索引时按[实际时间线](scripts/timeline.py)核对步骤原序号，使用[离线筛选](assets/timeline.js)切换用例或尝试。筛选只改变步骤可见范围，概览仍是全批统计。保留关联对象、调用、返回及未接续状态，未执行计划项不占实际序号。点页首问题或末尾[阶段原件](scripts/stage_footer.py)的原步骤链接，跨例跳转时恢复全部用例。无时间索引时沿用原件的用例与尝试顺序，不推测穿插时点。时间索引与原步骤冲突时核对同一批次的原始观察，禁止手工改序后冒充原件。

### 请求业务复核时

交付后保留本次返回的 `review_version` 和完整交付引用。读[业务复判交接](references/business-review.md)和[两轮校验入口](scripts/business_review.py)，从同版原件整理最小首轮包。由协调者启动不继承执行对话的新上下文，封存其真实首轮意见后再交给同一位代理对照原判。第一轮禁止分享报告、原判、对话和其他代理意见。只读已获准证据，禁止重办业务。未授权、缺代理、缺证、版本不符和未完成要分别报告，不自行代填或改判。

### 请求格式复核时

按[格式复核交接](references/appearance-review.md)和[同版收件及复查](scripts/appearance_review.py)准备实际交付。另请一位不继承对话的代理离线核对页面、原图、原序、筛选、焦点和索引。只交付已获准材料，要求按清单中的[审阅任务原文](references/appearance-task.md)操作。逐图分列原文件和放大弹窗的实际可见内容。核对未查项，不能把文件可读或可滚动计为展示已查。原图错误或归属不明时交采集方。仅当正确原件唯一时，由生成器另存修正副本，保留首轮意见与新版复查。不得改写原判、重做业务或用自检代替独立意见。

### 同一链接的双检和裁决

探索先交付可读的日常链接。独立复核默认未请求。按用户或用例实际要求，通过 request_review(stage, roles) 登记业务 business、格式 appearance 或两项。正式 Playwright 报告和正式重建始终双检，判定沿用本次 V5。按[同版收件](references/review-progress.md)使用所选套件的[收件与登记](scripts/dual_review.py)及[统计与版本投影](scripts/review_panel.py)。明确要求双检时，协调者用两个互不继承的全新上下文，先封存双方独立意见再展示。业务代理首判后才能查看原判对照。缺角色、无宿主分派证据、未完成或有问题均不得宣告双检合格。对业务疑点按本批展示范围收件，改判重查新版。只读查看与刷新进度不重复派发。

### 只读查看补拍与报告质量

执行方修复并只读重访后，按原 observations.json 重建。通过[补拍证据读取](scripts/revisit_evidence.py)核对原运行、尝试、步骤、请求、对象、版本、稳定结果和真实采集时间。只接受执行方新留存的回执和原图。来源冲突时保留原版报告并退回查证。生成方与两位独立校验方均不得打开业务页补图。

查看 execution-summary.json 的 page_quality 和原始执行结果。按用例与分支统计截图待补，同例多次尝试按例去重，缺图步骤另计。缺图时报告质量未通过，图片齐全不代表复核通过。回读独立充分时保留业务通过数。原时点画面是唯一必验项而缺证时，不计为通过。稳定结果补图保留首次失败和对应 request_id，在新版索引查 revisit_of。按实际请求复查失效范围，不修改旧版副本。

按[补拍关联核对](scripts/review_repairs.py)区分已补足的历史采集故障与当前缺口。格式审阅逐行核对 history 指向的原请求、原步骤和实际补拍图，实际图片和已核对的历史关系分别计数。业务复判的同版材料也保留该关联。已拒绝的原文件单列，不能作为可用结果证据。

### 查回、重建与单文件复核

通过所选套件的 execution-report 包操作。先按原运行和登记识别唯一正文。产品不明保留原件先核实，模块待归类时仍可从其他已登记模块查回。重发已交付副本须另存新文件，不能覆盖当时版本。

- 查看用 review_status(stage)，只刷新当前校验进度用 refresh_status(stage)。二者均不重新派发。状态未同步时先核实原件，原异常已答复但尚未同步时从 $review 原入口恢复。
- [日常重建](scripts/daily_lifecycle.py)仅在确需重建的已登记探索上调用 rebuild_daily(stage)，stage 是原 stage.json 路径。补拍只能由执行方按原请求追加。获准修订审阅预期时另传 amendment 对象，四个字段为上版 version、原步骤 anchor、确认后的 expected_result 和 basis。保留执行原预期、原判、历史意见和旧版快照。业务复判按最新审阅预期独立判断，封存后才对照执行原判。改判仍从原裁决入口办理。每次变化后重新取得 review_delivery(stage)，按[逐项适用范围](scripts/review_scope.py)核对新版本中已沿用与失效的意见。仅向已请求角色交接其需复查的范围。一方暂不可用时分别标明。不改写 V5、原图、观察或已发便携文件。
- 对显式导出的新单文件使用[便携复核](scripts/portable_review.py)。inspect_portable(path) 离线查日常版本、内嵌逐图摘要、业务复判沿用情况及缺口。核对未修改的原版业务意见、实际授权和来源，旧版格式意见不能代表导出件。成对核验时按[同版交接](references/appearance-review.md)把原阶段 stage_record 传入便携审阅入口，分别收取两份格式意见。缺失历史绑定先查回原件，不能追认。
- 调用 prepare_portable_review(path, folder) 向独立新格式上下文交付清单和清单所列材料，核查实际导出件、每张提取原图与弹窗。收取真实答复后调用 receive_portable_review(path, folder, opinion, output, context=实际上下文, dispatch=实际分派引用)，output 为新 HTML 路径。待审原件保持不变。登记后逐图核对新文件内容版本和文件摘要。验签、图像摘要及程序替身均不能代替独立目视核验，未通过或有缺件时交付实际缺口。

### 按批准原稿核对四项结论

探索交付带有 `original_requirements.version=1.3` 时，用阶段报告与 `execution-summary.json` 逐例核对 `assessment`，按用例和分支汇总 `assessment_summary`。分别看执行进度、业务结果、异常与复核、证据质量。只读步骤只展示实际观察。在本步使用数据和业务截图旁逐项核对业务预期、实测值、判定与缺口。展开本步技术详情核对技术检查、定位器、依据及监测结果。视口图与整页图缺口分别核对。必要断言缺失即未判定，有明确不符则优先判失败并保留缺口。指定技术检查单列，按需诊断未请求不计故障。复核时从同批原件重建，保留每次尝试，旧记录不从通过字段推算新判定。正式阶段仍依本次 V5。

### 探索首发核对原计划，导出保留有效业务意见

交付两路探索时，按当批计划摘要和每次尝试身份核对原计划。已有登记明确缺绑定时保留缺口，禁止按当前版本回填。导出仅沿用同版、无未决分歧的有效业务复判。执行时未取图、归档原图遗失、导出时丢图和内容不符分别标明。业务意见仅针对日常版原材料，导出件需独立核图及布局。

## 分段探索报告

打开交付的日常 HTML，先读本段用例和分支的执行、业务、异常复核与证据质量，再核对任务已核和剩余步骤、业务、单次连续性、累计写入与未知风险。辅助图按张、整页缺口按步骤核对，业务缺口单计。正文只用本次可展示的实际输入，临场补读归原步骤，核对缺项、理由、许可、对象、时间、所见和来源。

按[分段来源](scripts/task_view.py)返回原运行、原报告、当时计划、用例分支、版本、尝试、停点和原生读值。引用、他方代办和换候选分列，不增加本段执行。需要重发时在所选项目用 rebuild_daily(stage)，[核对原件](scripts/task_edition.py)后按原运行交付。原报告快照保留。再次导出时核对 inspect_portable(path) 中 execution_summary.task_progress 与本次重发版本一致。便携件按运行号与原件引用回查项目，缺失的首返不补拍。
