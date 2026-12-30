# 依据 P1 交接原件评审用例

收到探索交付的 `next_action: "review"` 和 `p1_handoff` 后，在选定套件中调用 `skills/review/scripts/p1_review.cjs` 导出的异步函数 `reviewP1`。只引用 P0 的交接也从这里进入。代码不会改变原交接或观察原件。

第一次调用传入绝对路径 `p1_handoff`、可选的 `edits` 与 `points`。评审者先核实修订语义，每项文字改动只处理已见到的文案。程序核实该步、该次尝试及所引实测值。可直接修订的项目如下。

- 文字修订如 `{step_id:'schedule',field:'action',before:'点击起始日',old_text:'起始日',evidence_path:['control','label']}`。替换值从归档读取，原句必须一致，旧词必须只出现一次。可用来源包括控件的 label、name、id，以及通过的 readback.actual 和 page_result.actual。选择能直接证明所改词义的字段。
- 相邻步骤顺序修订如 `{step_id:'a',field:'order',before_step:'b'}`，表示将当前排在 b 后面的 a 移到 b 前面。两者必须在同一次尝试有相反的实测先后，且修订不破坏到达条件。
- 引用修订如 `{step_id:'a',field:'evidence_ref',before:null}`。使用当前手稿的旧引用或 null，新的引用从本次补探或已绑定的 P0 原件推导。
- 已确认预期与实测不符会进入 `conflicts`。如有修改预期的建议，用 `{step_id,field:'expected_result',before,after}` 一并展示，原预期保留。将原预期、实测和引用交用户裁定。
- 每个新增待验项提供 `{id,question,step}`。step 使用公开探索入口的完整步骤，包括唯一的新 step_id、condition、action、expected_result、操作和确定性断言。每项应可在获准页面起点独立执行。如要准备额外页面状态，应另行明确授权。向用户逐项展示具体条件、操作、预期和问题。

第一次评审只登记问题和修订依据。复入时把用户对具体项的实际答复传给 `decisions`，例如 `{past:'approve',future:'defer'}`。未答复的项目仍待决定，暂不补的项目标为 `deferred`。补探沿用交接记录的本轮执行器。已登记的尝试不会随重新打开或重复确认而再次派发。出现未确认尝试时先核查现场。

- **Midscene** 用 `reviewP1({p1_handoff,decisions,page,PlaywrightAgent})`。传入本轮已授权起点的页面，以及该步需要的已授权模型和输入。可按原阶段传 `python`、`agentOptions`、`maskSelectors` 和 `captureUnknown`。只执行批准项，出现非通过结果时停止本次余下操作。
- **Chrome** 每项还需提供 `target_url`，在 `step` 中提供 `business_object` 和原生 `chrome` 步骤。它沿用 Chrome 探索的动作、输入、目标与确定性回读字段。向用户展示确切页面、业务对象、动作、数据、预期和原图范围。一次复入最多批准一个新 Chrome 项。传入该项实际答复的 `approval_ref`，根据即时返回的 `exploration_handoff` 执行一次。使用同一套件的 Chrome 常规预留、同页核验和发布入口，直接使用绑定摘要的计划文件。得到发布结果后另行传入 `chrome_result: {id,delivery}`。拿不到已归档结果且操作结果未明时传 `chrome_result: {id,unknown_reason}`。保留原尝试；不重新派发。

返回 `draft`（修订稿）、`revisions`（原文、改后、实际引用）、`conflicts`、`questions`、`points`、`next_action` 和 `review_file`。将修订对照及未决项交给用户。有待决定项或预期分歧时 next_action 为 ask-user。逐项读取 points 的执行状态和 ref；deliver 不代表所有待验项已通过。持久化结果在交接目录的 p1-review.json，和输入手稿分开保存。运行中断时，先核对原尝试与日志；进程退出后操作系统会释放评审锁，已经保留的尝试不会自动重跑。unresolved 列出原交接中受阻、证据不足或未执行的步骤；ask-user 要求将这些缺口告知用户。补探通过的新增项连同证据引用写入修订稿，暂不补的项仍保留在 points。

## 只引用已证明的事实

对带有 `p0_ref.stage` 的新引用，核对源阶段、原用例版本、计划与观察摘要。仅选值的 `fact` 指向原步骤的 `control_result.actual`。保留 `source_status` 和 `gap`。原步受阻但独立证明了值时，只按该值交付，不用它修订标签、颜色或其他文案。打开评审时应能读取原件和对应探索包。发现版本、事实或摘要不符时停止并查原件。

## 本轮授权与停点

新交接的 `approval.step_ids` 保存已批准范围。`stop` 表示无法安全抵达，保留缺口，先只读核实。不得把已成功或不确定的提交换个步骤名重新提出。新增操作逐项展示业务对象、动作、输入、风险、结果与次数。选择操作保留 `risk_level` 和 `max_actions`。复合查询使用原 `allowed_actions`，需要前序状态的操作不能拆成独立评审项。重新打开时只传原交接，已领用的尝试只接收对应原件。

## P1 逐项引用与原异常

按 p0_ref 的 stage、case_version、run_id、case_id、branch_id、attempt_ref、step_id、原件与计划摘要查回。scope 中的 source_status 是当时步骤结论。assertion 是本项引用的断言。findings 保留原判、发生标识、来源与观察步、现场缺图原因、history 中历次答复及脱敏依据、effective 中的最近决定。defer 和 request_evidence 仍待确认。技术和提示监测范围分别在 technical_coverage 和 feedback_coverage。monitoring_gap 指出提示监测缺口。仅展示已获准的脱敏范围。

旧版快照缺少条件和对象时，按绑定页面完整 URL 作为 condition、目标 selector 作为 business_object，核对目标角色、名称、uid 摘录、回执、动作、输入和同页回读。保留封存版本。对于原计划中有 write_guard 的写入，原书面步骤及初稿填对应记录的 object_id，按原计划、独立写入结果和唯一自然响应逐一核对。

将“该对象已审核”与“全流程无错”写成不同项。前者用原操作与对应的可见结果断言。后者标记 evidence_required 为 error-free-process，单步证据不足。单独核对一步的指定提示时保留原 feedback，expectation 为 no-error，显式列出相同 channels。只有同文档、同动作范围、监测完整且未见事件的明确断言可直接引用。原件缺少监测或只有最终读值时不能推断全程无错。现场图另列 evidence_required 为 incident-image，回读后普通截图不作现场图。

已登记答复由同套件 review 只读核对，需本机 Python。冲突或历史不可核实保留 review-history-conflict 或 review-history-unverified。sync_required 只提示登记待同步。旧原件只读，不迁移续跑。全覆盖只交 P1 评审，复核答复不构成补探许可。

重开 reviewP1 时按原件重读答复，发现已变更则比对当前材料，保留旧交接。

## P1 异常补探与防重提

先读 stop 和 entries 的 required_by、p0_ref、current_ref。核实本轮异常及监测范围，不把原任务已审核推断为本轮通过。要求补证、答复异常和继续探索分别记录，不从中生成批准项。用户逐项批准新提议后，Chrome 分支还须回查原批次和本项目同页的保留写入计划。危险或无法核实则保留停点，禁止改运行号重试。只有主入口可另行核对正式执行资格。

## P1 补探与查回

按所选原件查回原步骤和分支尝试。两种来源的只读终态都要有绑定的独立读值。首次打开和重开时，使用本轮套件复核初稿 data、原计划、实际观察来源和逐项原件。scope.native.technical 单列指定技术检查及未核实原因。分开核对 scope.native.interface 与 scope.native.acceptance。页面已确认受理且接口归属不明时，保留页面事实和接口缺口，不能重提。original-page 要核当步对象、时点、现场复核时间与画面依据、整页原图和回执。辅助图缺失不触发重做。scope.images 指向原观察当时记录的图，使用前按原图摘要及尝试核对，缺图不作视觉证明。查看 scope.findings 中的原判、差异、当前有效决定和历史。单独列明未验证的无错要求。复核答复不授予补探权限。既有交接的原件或有效历史改变时，重新离线比对并保留原交接。

Midscene 交接中的 approval.answers 保存本轮新增目标的逐项答复，selection 和 required_by 标明原范围补查、选定项及抵达用途。prior_ref 只保留原失败、监测缺口和待审历史，不能当通过依据。重开直接查看原交接，不再询问或派发已经处理的目标。Chrome 仍须逐项确认操作和安全抵达。写入须声明实际风险和可绑定的对象、命令及结果。改名、换定位或新编号不会恢复已用的写入许可。除原尝试外还需查当前项目同目标的 P1 预留，Midscene 在派发前保存 midscene-write.json，评审提议的文件带运行号前缀。预留缺少回执时停止，先查原件。跨项目或页面变化由办理人另行核对，不从新地址推定可重提。只查看已有交接时仅将 p1_handoff 交给评审，禁止为查回重新发起探索。
