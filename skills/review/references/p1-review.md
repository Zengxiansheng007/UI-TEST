# 依据 P1 交接原件评审用例

收到探索交付的 `next_action: "review"` 和 `p1_handoff` 后，在选定套件中调用 `skills/review/scripts/p1_review.cjs` 导出的异步函数 `reviewP1`。只引用 P0 的交接也从这里进入。代码不会改变原交接或观察原件。

第一次调用传入绝对路径 `p1_handoff`、可选的 `edits` 与 `points`。评审者先核实修订语义，每项文字改动只处理已见到的文案。程序核实该步、该次尝试及所引实测值。可直接修订的项目如下。

- 文字修订如 `{step_id:'schedule',field:'action',before:'点击起始日',old_text:'起始日',evidence_path:['control','label']}`。替换值从归档读取，原句必须一致，旧词必须只出现一次。可用来源包括控件的 label、name、id，以及通过的 readback.actual 和 page_result.actual。选择能直接证明所改词义的字段。
- 相邻步骤顺序修订如 `{step_id:'a',field:'order',before_step:'b'}`，表示将当前排在 b 后面的 a 移到 b 前面。两者必须在同一次尝试有相反的实测先后，且修订不破坏到达条件。
- 引用修订如 `{step_id:'a',field:'evidence_ref',before:null}`。使用当前手稿的旧引用或 null，新的引用从本次补探或已绑定的 P0 原件推导。
- 已确认预期与实测不符会进入 `conflicts`。如有修改预期的建议，用 `{step_id,field:'expected_result',before,after}` 一并展示，原预期保留。将原预期、实测和引用交用户裁定。
- 每个新增待验项提供 `{id,question,step}`。step 使用公开探索入口的完整步骤，包括唯一的新 step_id、condition、action、expected_result、操作和确定性断言。每项应可在获准页面起点独立执行。如要准备额外页面状态，应另行明确授权。向用户逐项展示具体条件、操作、预期和问题。

第一次评审不接受预先填好的答复。复入调用 `reviewP1({p1_handoff,decisions:{past:'approve',future:'defer'},page,PlaywrightAgent})`。仅把用户实际答复转成对应项决定，没有答复不传该项。传入的 page 必须是本轮已授权起点；模型、页面内容与写权限沿用已有授权范围。可按原阶段传 python、agentOptions、maskSelectors 和 captureUnknown。只对单项同意的步骤启动正常阶段并归档，失败后停止本次余下动作。没有答复的项目仍待决定，暂不补的项目标为 deferred。再次读取只需传 p1_handoff。同一次交接的方案冻结，重复确认不会重跑已声明尝试的项目。

返回 `draft`（修订稿）、`revisions`（原文、改后、实际引用）、`conflicts`、`questions`、`points`、`next_action` 和 `review_file`。将修订对照及未决项交给用户。有待决定项或预期分歧时 next_action 为 ask-user。逐项读取 points 的执行状态和 ref；deliver 不代表所有待验项已通过。持久化结果在交接目录的 p1-review.json，和输入手稿分开保存。运行中断时，先核对原尝试与日志；进程退出后操作系统会释放评审锁，已经保留的尝试不会自动重跑。unresolved 列出原交接中受阻、证据不足或未执行的步骤；ask-user 要求将这些缺口告知用户。补探通过的新增项连同证据引用写入修订稿，暂不补的项仍保留在 points。
