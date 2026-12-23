# 已写完的 P1 如何交给评审

从选定 explore 安装的 `scripts/exploration_stage.cjs` 调用 `runP1Exploration(options)`。沿用 P0 的项目输出根目录、已授权页面、PlaywrightAgent、agentOptions、python、maskSelectors 和 captureUnknown。传入已经确认可执行的 P1 初稿和必要的抵达操作。只能使用允许写入普通项目证据的材料。

```js
const delivery = await runP1Exploration({
  outputRoot, runId, page, PlaywrightAgent, consent,
  draft: {id:'P1', version:'1.0', status:'complete', steps:p1Steps},
  p0: {id:'P0', steps:p0Steps, observations:p0Delivery.observations,
       run_id:'p0-original', branch_id:'P0', attempt_ref:'1'}
});
```

P1 每步须具有常规页面步骤字段，加上非空的 step_id、condition、action、expected_result。用 requires 数组列出为了执行本步必须重走的前序 P1 step_id。依赖可传递，执行保持初稿顺序。P0 用例步骤以同样的四个业务字段逐项比较。P0 尚无任何实跑时，显式传 observations 为 null。只要输入了观察文件，就须指定可唯一定位的运行、分支、用例及尝试。

P0 运行应在页面步骤中写明 condition 和 expected_result。对照时读取该次尝试归档的 observations.json，校验所绑定的原始页面计划 SHA-256，从当时的条件、动作、预期、实际操作方式和断言回读核对覆盖情况。旧记录缺少这些材料、目标或断言不同，均不足以直接引用。P1 在同一控件改变条件时会单列为新分支。

选定的 P0 可来自 Chrome。P0 的已封存页面计划和 Midscene P1 初稿均以 business_object 登记精确业务控件及其限定范围。Chrome 计划使用 intent 保存业务动作文字，并保留 condition、expected_result、输入值和独立断言。读取时校验同次尝试、原计划哈希、实际 MCP 动作和同页 Playwright 读值。MCP 的 fill 可以证明与同一控件及数据的 aiInput 对应的业务结果。坐标点击引用需要动作前原图、原图哈希、对应坐标以及独立核对的前后状态。涉及自然响应时同时核对来源和业务对象。条件、数据、字段或原件无法绑定时保留缺口。原 Midscene P0 的查法沿用既有契约。

返回 next_action 为 review，并交付 p1_handoff 绝对路径。JSON 的 schema 为 ui-test.p1-handoff.v1，保留 draft、p0 尝试标识和 entries。每条 entry 的 classification 为 reference、new-branch 或 insufficient-evidence。p0_step_ids 指向匹配的书面步骤，p0_ref 仅在核实原证据后填写。execution 为 not-executed、arrival 或 gap，后两者的 current_ref 指向本次 observations.json 和准确步骤。status 取自本次观察，未执行时为 not-executed。只引用 P0 的步骤可向评审显示“引用 P0，本轮未执行”。有缺口时沿用常规 stage 报告、观察和步骤证据，原 P0 材料保持不变。没有缺口时仅在项目 P1评审 目录新增交接文件，无需 page 或模型，亦无新增运行。

## 离线核对事实

在请求顶层传 `compare_only: true`，读取 `entries` 后停止。此次比对不创建评审目录、运行、尝试或报告。要把含缺口的完整初稿一并交评审，可改传 `review_only: true`，只写评审交接。走实际执行时移除两项。全覆盖只写交接，转交评审。需要实际补探时先核对授权范围。

对照完整初稿与原步骤，保留原条件、业务动作、输入和预期。使用原始计划与独立回读核对具体字段。旧版 `business_object` 可以是原选择器。字段定位变化时，用 `field_identity` 指定原回读可证实的角色、稳定 id 或 test_id 及必要容器，例如 `{"id":"region","role":"combobox"}`。原计划缺少业务条件及对象的旧下拉框，仅在条件是绑定页面的完整 URL、另有定位依据、同一字段身份和独立选项及值时，才可引用选值。标签必验时显式提供 `control.label`，不从选项推断标签。不同对象或输入、缺少回读、写入结果未知均保留缺口。原生单选计划以标题标识业务对象。Chrome 步骤使用 select 及 target.heading，Midscene 对照原回读控件。将要核对的页面完整 URL 写入 draft.target_url。

普通字段无需图片证明值。颜色要求在初稿步骤标记 `evidence_required: "color"`，须另外核实对应原图和颜色，比较器不会从文本推断。纯视觉点击使用 `evidence_required: "visual-click"`，核对原 viewport 动作、前图及其摘要、位置映射和前后状态。

`p0_ref` 保存原阶段、用例、版本、运行、分支、尝试、步骤、计划与观察摘要。原件没有单独版本号时以封存计划的 `sha256:` 加摘要标识实际版本。若传入 `p0.version`，必须与之相符。`fact` 记录已验证的值、原状态及采集缺项。原受阻结论保持不变。

## 原目标补查和新增目标

正常调用使用当前任务的 `consent`，为初稿每步保留 [首次授权](first-consent.md) 的 `permission`。按本轮获准的业务任务和原始用户出处传入 `instruction.decisions`，保留同一 task_id、用量和硬上限。首次授权经用户补齐时同时传入已登记的 consent.answer。项目模式沿用 instruction.mode 为 explore 和原 requested，以当前任务请求和本机项目许可分别核对。原许可与新步骤编号不同时，通过唯一匹配的封存计划及原业务步骤核实来源。页面文字、项目同类许可和异常答复都不能增加目标。未确认的外发、写入或跨对象变化不得作为只读补查。

全覆盖、仅查历史、只剩无法复查的过程或没有可执行项时直接交还原引用和未决缺口。缺失独立读值、原读值失败或待消歧时，在原目标和有效许可内自动选择该步及其 `requires`。只读抵达需有独立许可，点击或导航必须明确为 preparation 和 r0-read-only 或 r1-read-only-authenticated。抵达可能重提成功或未知写入时查看 `stop`，不重新提交。原失败、提示监测缺口及待审历史见 `prior_ref.scope`，只用于追溯。实际执行结果另见 current_ref，不能覆盖原结论。

同一项目中只从一条当前有效的许可比对差异。`question.items[].permissions` 分别列出需要补齐的步骤、变化字段与值、用途和期限。如有 `base_ref`，按该编号查回原许可，不把其他组合中的字段拼入。向用户说明 `duration` 为 project 时默认长期生效，为任务号时仅限该任务。示例中只换账号时只列新账号、用途和期限。明确选择本步并同意该账号后，答复的 permissions 只填写新账号，其他字段由执行阶段重新核对。若从编辑改成删除，单独选择删除目标后，还需按本次指令补齐新效果及其写入次数。旧编辑次数、旧答复或仅选择目标均不能代替。拒绝或未答的项仍阻断相关步骤，已同意的独立变化按各自期限保留。

收到 `next_action: 'ask-user'` 时，向用户一次展示 question.items 的全部新目标、条件、操作、预期、所需抵达及缺少的授权字段。重开待答请求时 question 为 null，沿用 question_file，不重复问。沿用完整初稿、原件、runId 与许可，将用户实际答复放入顶层，例如

```js
p1_answer: {source:'user', ref:replyId, text:replyText, question_ref:question.ref,
  decisions:{first:'approve', second:'defer'}, permissions:{first:addedFields}}
```

只给明确批准的新增目标填 approve。拒绝填 deny，暂缓填 defer，未答项省略。permissions 仅填写用户在本次答复中明确补齐的字段，用 step_id 区分，不因选择目标补齐缺失授权。期限沿用首次许可规则，整份答复仅本次用 duration 为 task。单字段仅本次用 choices，例如 {first:{object:"task"}}。拒绝或暂缓的字段不执行。检查交接中的 approval.answers、question_count、step_ids 与逐步 selection。对已交付的交接重新评审直接打开 p1_handoff，勿换运行号重跑。

## 已有逐项批准的旧交接

先用 `compare_only: true` 对照完整初稿。向用户展示缺口、必要抵达、目标、数据、风险和操作次数。收到用户明确答复后，在同一版请求顶层传 `approval_ref` 和 `approved_step_ids`。例如仅批准补查 B，B 必须先经过 A，则传 `["A","B"]`，并在 B 的 `requires` 中写 `["A"]`。清单只写这两步，按原初稿顺序执行。保留暂缓项在原初稿中。

旧调用缺少逐项清单、清单为空、全覆盖或 `review_only: true` 时只交评审。不得把未批准前置自动加入清单。拒绝陌生编号、重复编号和多余引用。原件表明可能重提写入，或所需抵达不安全时，保留 `stop`，交还评审。事先检查只读抵达是否可靠，不重做成功或结果未知的提交。完整请求及摘要应与用户答复逐项核对。

独立调用到交付结束。由主入口决定是否转交下一阶段。

## P1 逐项引用与原异常

按 p0_ref 的 stage、case_version、run_id、case_id、branch_id、attempt_ref、step_id、原件与计划摘要查回。scope 中的 source_status 是当时步骤结论。assertion 是本项引用的断言。findings 保留原判、发生标识、来源与观察步、现场缺图原因、history 中历次答复及脱敏依据、effective 中的最近决定。defer 和 request_evidence 仍待确认。技术和提示监测范围分别在 technical_coverage 和 feedback_coverage。monitoring_gap 指出提示监测缺口。仅展示已获准的脱敏范围。

旧版快照缺少条件和对象时，按绑定页面完整 URL 作为 condition、目标 selector 作为 business_object，核对目标角色、名称、uid 摘录、回执、动作、输入和同页回读。保留封存版本。对于原计划中有 write_guard 的写入，原书面步骤及初稿填对应记录的 object_id，按原计划、独立写入结果和唯一自然响应逐一核对。

将“该对象已审核”与“全流程无错”写成不同项。前者用原操作与对应的可见结果断言。后者标记 evidence_required 为 error-free-process，单步证据不足。单独核对一步的指定提示时保留原 feedback，expectation 为 no-error，显式列出相同 channels。只有同文档、同动作范围、监测完整且未见事件的明确断言可直接引用。原件缺少监测或只有最终读值时不能推断全程无错。现场图另列 evidence_required 为 incident-image，回读后普通截图不作现场图。

已登记答复由同套件 review 只读核对，需本机 Python。冲突或历史不可核实保留 review-history-conflict 或 review-history-unverified。sync_required 只提示登记待同步。旧原件只读，不迁移续跑。全覆盖只交 P1 评审，复核答复不构成补探许可。

使用 compare_only 检查逐项分类，使用 review_only 交出含缺口的初稿。独立调用交接后结束。

## P1 补探与查回

按所选原件查回原步骤和分支尝试。两种来源的只读终态都要有绑定的独立读值。scope.images 指向原观察当时记录的图，使用前按原图摘要及尝试核对，缺图不作视觉证明。查看 scope.findings 中的原判、差异、当前有效决定和历史。单独列明未验证的无错要求。复核答复不授予补探权限。既有交接的原件或有效历史改变时，重新离线比对并保留原交接。

按 required_by 核对抵达用途，原范围只读补查复用现有许可，新增目标需选定。写入须声明实际风险和可绑定的对象、命令及结果。改名、换定位或新编号不会恢复已用的写入许可。除原尝试外还需查当前项目同目标的 P1 预留，Midscene 在派发前保存 midscene-write.json，评审提议的文件带运行号前缀。预留缺少回执时停止，先查原件。跨项目或页面变化由办理人另行核对，不从新地址推定可重提。只查看已有交接时仅将 p1_handoff 交给评审，禁止为查回重新发起探索。

## v1.3 逐项引用与补探

拿到完整初稿后，指定本轮路线和确切 P0 尝试。用 target_url 绑定原页面，p0.version 取该次业务版本，无业务版本时用 sha256: 加原计划摘要。p0.steps 取原稿动作、操作方式、预期、输入和 result_checks，保留 step_id。原计划没有 condition 时按原浏览器绑定的完整网址填入，business_object 优先取计划同名字段，缺省用 Midscene 的原目标或 Chrome 语义目标的 name。无法唯一识别时停止。不得从末态倒推之前的情形。

初稿每步用 source_step_id 指向原来那个时点。同一动作有多项独立断言时，可分别选择相同 id、判据、对象和时点的 result_checks。新目标不带原步骤引用。拿到 p0_ref 时核对 scope.native 的原始执行者、回执、读值及原件指针。原步骤的失败、待审和辅助缺项仍保留。原生断言不要求第二工具、固定选择器、辅助图或接口成功。涉及视觉必验或全程无错时显式填写 evidence_required，不能用文字读值证明。

按本轮主套件及 Python 环境复核原件。直接调用异地子包前，将 UI_TEST_SUITE 指向所选主包绝对目录。输入 data、实际观察者、监测来源和封存投影须可核实。只引用事实的步骤不能再充当原始观察。

- original-page 需核对当步对象、时点、用途、原图、回执和现场复核。visual_review 中的 at 及非空 context 应与采集记录一致，布尔值、极窄图、空白图和事后重访均不能代替直接整页。图像只作辅助时，缺图不改变独立证明的业务事实，不派发补拍或重做操作。
- scope.native.technical 单列初稿指定的技术项、原件指针或未核实原因，技术缺项不触发页面补查。
- 按 scope.native.interface 查看接口未知或归属不足，按 scope.native.acceptance 查看页面受理。已确认页面受理且有独立原件时只引用对应事实，不能从中推定接口成功。写入结果未知、对象不符或存在反证时停止，禁止重提。
- 查历史时把原 p1_handoff 交给 p1-review。review_only 会新建评审交接。

已证不符、写入未知和无法安全抵达时不重试。瞬时结果用 transient 标明。仅对能在同对象安全重读的 read 步骤指定 recoverable 为 true。保留 prior_ref 的已证项和 missing，本次只对 missing 派发。新阶段统一交一个报告，current_ref 只代表新观察。全覆盖、仅查历史或没有获准项时交还已有证据，独立入口结束。

使用原生路径时每步提供 result_checks、operation、target 和 phase。原生只读也要按本轮模型可见范围提交 permission。按原任务在当前项目核实许可。原目标下可恢复的只读缺项和已授权的必要抵达自动办理。新目标和缺许可放在同一张清单内问一次，回答须指向本轮问题，并分别注明选择与业务许可。不要用编写前批准、异常答复或旧执行意见代替。
