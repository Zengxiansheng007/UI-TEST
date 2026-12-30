# Compare and deliver a Chrome P1 round

Keep the complete draft and any Midscene `result_checks[].read_hint` for comparison, review and reopening. Reference only verified original facts. Before reserving a new run, check the final approved gaps and necessary arrivals, including both the executable steps and their original criteria. If any of these still require a Midscene hint, stop without saving the plan and report the unsupported criterion. Never remove a requirement to make a Chrome action executable.

From `$ui-test`, choose Chrome for the current exploration round using `route PACKET.json --executor chrome`. Invoke the resolved `explore-chrome` package. For an independent `$explore-chrome` request, start here with its selected suite and project. Use the normal P0 execution contract only after the offline comparison identifies actions.

Supply one UTF-8 JSON request with the approved `run_id`, `branch_id`, `attempt_ref`, `target_url` and `approval_ref`. Include `draft` with `id`, `version`, `status` set to `complete` and the complete ordered `steps`. Include `p0` with its original case `id` and written `steps`. Identify exactly one genuine Midscene or Chrome `observations.json` by `run_id`, `branch_id`, `attempt_ref` and `observations_sha256`. A Chrome viewport reference requires the original before-action image, its digest and mapped click coordinates, and independently verified before and after states. Use `observations: null` for a written P0 without evidence. Read only original evidence approved for this project.

Both sets of written steps require `step_id`, `condition`, `action` as business wording, and `expected_result`. For each draft step add `business_object` as the exact independently scoped selector and `chrome` as the native plan fields from [the Chrome execution contract](p0-runtime.md), including `action` and `verify`. For a fill, bind the exact input and post-action control value. Use `data` for additional structured business inputs if the original uses it. Record the optional `requires` array of earlier draft steps needed to reach a gap. Keep a separate reviewed target for a scoped click whose resulting assertion is on another element.

```text
node scripts/p1_exploration.cjs --project PROJECT prepare REQUEST.json --approved-sha256 SHA256
```

The SHA-256 binds the approved request bytes. Start with the complete draft before opening Chrome, reserving an exploration run, or calling any browser tool. The comparator checks the archived attempt, selected plan digest and approved target URL. Chrome P0 supplies the plan URL and its saved browser binding. Midscene P0 supplies the URL from the hash-verified archived `confirmed-scope.json` dependency. A different path, query, fragment, origin or port leaves a gap, as does missing page provenance in an older archive. The comparator verifies the selected plan's business conditions, object, operation, inputs and expectations against actual scoped Playwright readback. A shared placeholder or a successful tool reply alone cannot support a reference.

When `next_action` is `review`, return `p1_handoff` to the requester or the main Skill. Only the P1 review handoff is written. The historical reference names the exact run, case, branch, attempt, step and original observations. No exploration run or report is created.

When `next_action` is `explore`, inspect `actions` and their `arrival` or `gap` roles. Supply only the returned `chrome_plan` and `plan_sha256` to `publish.py prepare`, then use the official MCP and same-tab verification from the [Chrome execution contract](p0-runtime.md). Resolve each selected step's exact target on the current business page. Retain the scope and stop conditions of the approved request. Avoid any business action for other reference steps. Preserve the stop and any unknown outcome if execution cannot continue.

Save the normal publication JSON as `DELIVERY.json`. Return the current and historical references with the published originals:

```text
node scripts/p1_exploration.cjs --project PROJECT finish REVIEW_ID DELIVERY.json
```

Check `p1_handoff`, the shared offline report and the original evidence. `classification` records coverage from P0, `execution` records an actual `arrival` or `gap` action, and `current_ref` points to this round's sealed evidence when available. Keep the original P0 reference even when a covered step had to be reached again. Stop the independent call after delivering the result. With `$ui-test`, the main Skill passes the returned handoff to `$review`.

## 离线核对事实

在请求顶层传 `compare_only: true`，读取 `entries` 后停止。此次比对不创建评审目录、运行、尝试或报告。要把含缺口的完整初稿一并交评审，可改传 `review_only: true`，只写评审交接。走实际执行时移除两项。全覆盖只写交接，转交评审。需要实际补探时先核对授权范围。

对照完整初稿与原步骤，保留原条件、业务动作、输入和预期。使用原始计划与独立回读核对具体字段。旧版 `business_object` 可以是原选择器。字段定位变化时，用 `field_identity` 指定原回读可证实的角色、稳定 id 或 test_id 及必要容器，例如 `{"id":"region","role":"combobox"}`。原计划缺少业务条件及对象的旧下拉框，仅在条件是绑定页面的完整 URL、另有定位依据、同一字段身份和独立选项及值时，才可引用选值。标签必验时显式提供 `control.label`，不从选项推断标签。不同对象或输入、缺少回读、写入结果未知均保留缺口。原生单选计划以标题标识业务对象。Chrome 步骤使用 select 及 target.heading，Midscene 对照原回读控件。将要核对的页面完整 URL 写入 draft.target_url。

普通字段无需图片证明值。颜色要求在初稿步骤标记 `evidence_required: "color"`，须另外核实对应原图和颜色，比较器不会从文本推断。纯视觉点击使用 `evidence_required: "visual-click"`，核对原 viewport 动作、前图及其摘要、位置映射和前后状态。

`p0_ref` 保存原阶段、用例、版本、运行、分支、尝试、步骤、计划与观察摘要。原件没有单独版本号时以封存计划的 `sha256:` 加摘要标识实际版本。若传入 `p0.version`，必须与之相符。`fact` 记录已验证的值、原状态及采集缺项。原受阻结论保持不变。

## 本轮只办理逐项获准的范围

先用 `compare_only: true` 对照完整初稿。向用户展示缺口、必要抵达、目标、数据、风险和操作次数。收到用户明确答复后，在同一版请求顶层传 `approval_ref` 和 `approved_step_ids`。例如仅批准补查 B，B 必须先经过 A，则传 `["A","B"]`，并在 B 的 `requires` 中写 `["A"]`。清单只写这两步，按原初稿顺序执行。保留暂缓项在原初稿中。

旧调用缺少逐项清单、清单为空、全覆盖或 `review_only: true` 时只交评审。不得把未批准前置自动加入清单。拒绝陌生编号、重复编号和多余引用。原件表明可能重提写入，或所需抵达不安全时，保留 `stop`，交还评审。事先检查只读抵达是否可靠，不重做成功或结果未知的提交。完整请求及摘要应与用户答复逐项核对。

独立调用到交付结束。由主入口决定是否转交下一阶段。

总入口的 Packet 按实际交回的 actions 和计划建立，保持原步骤 ID、意图、动作、结果和风险一致。复合步骤的 chrome 保持 P0 原父步骤参数、一次限额与 allowed_actions。需要前一步的弹窗操作同时填写 chrome.from_step 和该步的 requires。两入口均以 runChromeCase 消费预留的原计划，不能展开成新增的授权步骤。

## P1 逐项引用与原异常

按 p0_ref 的 stage、case_version、run_id、case_id、branch_id、attempt_ref、step_id、原件与计划摘要查回。scope 中的 source_status 是当时步骤结论。assertion 是本项引用的断言。findings 保留原判、发生标识、来源与观察步、现场缺图原因、history 中历次答复及脱敏依据、effective 中的最近决定。defer 和 request_evidence 仍待确认。技术和提示监测范围分别在 technical_coverage 和 feedback_coverage。monitoring_gap 指出提示监测缺口。仅展示已获准的脱敏范围。

旧版快照缺少条件和对象时，按绑定页面完整 URL 作为 condition、目标 selector 作为 business_object，核对目标角色、名称、uid 摘录、回执、动作、输入和同页回读。保留封存版本。对于原计划中有 write_guard 的写入，原书面步骤及初稿填对应记录的 object_id，按原计划、独立写入结果和唯一自然响应逐一核对。

将“该对象已审核”与“全流程无错”写成不同项。前者用原操作与对应的可见结果断言。后者标记 evidence_required 为 error-free-process，单步证据不足。单独核对一步的指定提示时保留原 feedback，expectation 为 no-error，显式列出相同 channels。只有同文档、同动作范围、监测完整且未见事件的明确断言可直接引用。原件缺少监测或只有最终读值时不能推断全程无错。现场图另列 evidence_required 为 incident-image，回读后普通截图不作现场图。

已登记答复由同套件 review 只读核对，需本机 Python。冲突或历史不可核实保留 review-history-conflict 或 review-history-unverified。sync_required 只提示登记待同步。旧原件只读，不迁移续跑。全覆盖只交 P1 评审，复核答复不构成补探许可。

使用 compare_only 检查逐项分类，使用 review_only 交出含缺口的初稿。独立调用交接后结束。

## P1 异常补探与防重提

从完整初稿开始。把用户批准的一项缺口与确有必要的安全抵达分开，逐个列出抵达动作，把所依赖的步骤编号写入 requires。按初稿顺序办理。required_by 记录本次抵达是为了哪一步。只有实际动作才计入 execution，未派发时查停点。不要把补图、要求补证、改判或暂缓写成批准清单。只审阅使用 review_only。独立调用交付后停止。

从报告末尾打开本轮确认的 Chrome 计划。p1.source 标识原批次及尝试，p1.handoff 是相对于项目的交接文件。该文件在 finish 核验本轮交付后可读。按 p0_ref 回查原始事实及历史裁决，按 current_ref.scope 和原件核对本轮发现、监测缺口、写入状态和处置依据。历史结果不能证明本次全程无错。重入已完成的同一份请求只返回评审交接。未完成时保留原尝试，核对原件后继续交付，禁止再次派发。

公开 prepare 与评审新提议会查目标原件、当前项目的 P1评审 和 运行 目录中单例或批量计划的同页写入。按选定尝试核对原计划 case_version，另存计划摘要，旧材料缺少业务版本时只以摘要定位。只有原发布器通过 check-undispatched 只读核对原批准计划、原始回执、封存观察、登记、报告和证据一致，才能排除对应尝试中已证实未派发的单步。缺件、冲突或无法验证时停下。写入次数预留后因前提变化而未派发，原许可次数仍已占用。再次提出该写入须有独立的新批准，仍须在派发前按本次 write_guard 核实对象、状态及权限。同页其他计划仍须逐项核对，新增动作须取得本轮批准并满足原有前置。跨项目、不同网址、改用另一对象标识或无法可靠绑定时，办理人先独立核对历史和真实写入，再决定是否有安全的只读抵达方式。实际授权和当前权限仍须由宿主核对。

## P1 补探与查回

按所选原件查回原步骤和分支尝试。两种来源的只读终态都要有绑定的独立读值。scope.images 指向原观察当时记录的图，使用前按原图摘要及尝试核对，缺图不作视觉证明。查看 scope.findings 中的原判、差异、当前有效决定和历史。单独列明未验证的无错要求。复核答复不授予补探权限。既有交接的原件或有效历史改变时，重新离线比对并保留原交接。

逐项确认新操作和必要的安全抵达，按 required_by 核对其用途。写入须声明实际风险和可绑定的对象、命令及结果。改名、换定位或新编号不会恢复已用的写入许可。除原尝试外还需查当前项目同目标的 P1 预留，Midscene 在派发前保存 midscene-write.json，评审提议的文件带运行号前缀。预留缺少回执时停止，先查原件。跨项目或页面变化由办理人另行核对，不从新地址推定可重提。只查看已有交接时仅将 p1_handoff 交给评审，禁止为查回重新发起探索。

## v1.3 逐项引用与补探

拿到完整初稿后，指定本轮路线和确切 P0 尝试。用 target_url 绑定原页面，p0.version 取该次业务版本，无业务版本时用 sha256: 加原计划摘要。p0.steps 取原稿动作、操作方式、预期、输入和 result_checks，保留 step_id。原计划没有 condition 时按原浏览器绑定的完整网址填入，business_object 优先取计划同名字段，缺省用 Midscene 的原目标或 Chrome 语义目标的 name。无法唯一识别时停止。不得从末态倒推之前的情形。

初稿每步用 source_step_id 指向原来那个时点。同一动作有多项独立断言时，可分别选择相同 id、判据、对象和时点的 result_checks。新目标不带原步骤引用。拿到 p0_ref 时核对 scope.native 的原始执行者、回执、读值及原件指针。原步骤的失败、待审和辅助缺项仍保留。原生断言不要求第二工具、固定选择器、辅助图或接口成功。涉及视觉必验或全程无错时显式填写 evidence_required，不能用文字读值证明。

按本轮主套件及 Python 环境复核原件。直接调用异地子包前，将 UI_TEST_SUITE 指向所选主包绝对目录。输入 data、实际观察者、监测来源和封存投影须可核实。只引用事实的步骤不能再充当原始观察。

- original-page 需核对当步对象、时点、用途、原图、回执和现场复核。visual_review 中的 at 及非空 context 应与采集记录一致，布尔值、极窄图、空白图和事后重访均不能代替直接整页。图像只作辅助时，缺图不改变独立证明的业务事实，不派发补拍或重做操作。
- scope.native.technical 单列初稿指定的技术项、原件指针或未核实原因，技术缺项不触发页面补查。
- 按 scope.native.interface 查看接口未知或归属不足，按 scope.native.acceptance 查看页面受理。已确认页面受理且有独立原件时只引用对应事实，不能从中推定接口成功。写入结果未知、对象不符或存在反证时停止，禁止重提。
- 查历史时把原 p1_handoff 交给 p1-review。review_only 会新建评审交接。

已证不符、写入未知和无法安全抵达时不重试。瞬时结果用 transient 标明。仅对能在同对象安全重读的 read 步骤指定 recoverable 为 true。保留 prior_ref 的已证项和 missing，本次只对 missing 派发。新阶段统一交一个报告，current_ref 只代表新观察。全覆盖、仅查历史或没有获准项时交还已有证据，独立入口结束。

每步在业务层写 result_checks，chrome 内写 action、risk_level、语义 target 和 verify.native 为 true。缺口及必要抵达只按本轮逐项批准的 approved_step_ids 准备。需要集中征询时改用 collect_selection 为 true，不同时传 approved_step_ids。按 question.items 一次性展示候选和依赖。用户回答后保持原请求字段不变，追加 p1_answer 的 source 为 user、ref、text、question_ref 和 decisions（按编号 approve、defer、deny），重新核对请求摘要。拒绝、暂缓、未答复或未获准抵达均不可派发。此选择不提供模型、账号、业务操作或写入权限。缺实际权限时停在计划交接。重开沿用同一运行号，已有计划不重发。
