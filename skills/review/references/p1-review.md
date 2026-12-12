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
