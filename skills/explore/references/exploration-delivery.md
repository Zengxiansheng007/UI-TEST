# Midscene batch delivery

### Special exploration paths

**实际入口。** `explore/scripts/exploration_stage.cjs` 导出 `runExplorationStage`。从所选主包执行 `python scripts/ui_test_suite.py resolve explore`。独立调用从结果的绝对 `skill` 目录加载 `require(path.join(skill, 'scripts/exploration_stage.cjs'))`（`path` 为 Node 的 `node:path` 模块）。工作流 runner 则用 `require(process.env.UI_TEST_EXPLORE_ENTRY)`。仅对已获准的整批调用一次，不拆出关联写入。详见 [页面步骤](#run-a-confirmed-page-action)。

**先判断能否绑定。** 批准前能按规则生成的完整名称，在核实本轮日期、范围和唯一性后写入计划并冻结。绑定页面后可用本次可见来源的编号、名称和状态只读消歧。关联写入用 `business_target` 校验行或唯一按钮，不允许用 `interactive` 或接管替换。关联计划的 `linked_call.object` 必须预先确定，且每步 `write_guard.object.text` 与 `observe.response.object.value` 相同。仅当完整名称本身就是这一稳定标识，页面、自然请求、响应及写入记录均能按它核实时，才可这样绑定。

若唯一必需的写入编号在提交后才产生，当前入口不支持回填封存计划。整批依赖它时在首个写入前停止，不能猜编号试点。已有独立获准的创建时，只读核实原结果，交回原件、次数及剩余范围，不重复创建或补做未知写入。

在 [批次入口](../scripts/exploration_stage.cjs) 将获准的有序 `steps` 交给 `runExplorationStage`。先按 [监测与同页回读](#shared-monitoring-in-the-stage-entry) 核实原用例、当前页、模型可见范围及实际执行者。P1 仅对获准补探执行这些步骤。

- **动态目标**（如结果中刚生成的条目）用本轮回读的唯一业务标识与状态核实对象，保留原预期和实际定位依据。不能仅凭同名、排序或模型判断派发。
- **交互式**选择在获准 `aiTap` 上设置 `interactive`。由 `chooseTarget` 只返回当前候选的 uid 与依据。歧义、失效或不能重验时停止。由绑定该页的 Midscene 操作。核实同页、文档与框架，按下文选择核验方式。
- **关联用例**按 [关联审核、接续与纯读](#关联审核接续与纯读) 绑定 `linked_call`、`authorize`、原证据及接续点。清单中的同次审核只办一次。返回后核实当前对象、结果、权限与余量。

用 Playwright 做页面绑定、文档与框架身份核对和被动监听。原生步骤由 Midscene 操作和断言，Playwright 二次业务回读按需使用。原稿明示的核验、必要查回、写前保护和非原生步骤的原检查仍须执行。派发前核实网页反馈与技术异常两通道、写入授权和防重记录、必验、登记及阶段报告能力。对象、授权或写入余量与防重无法核实，先停相关动作。结果未知保留原尝试，停止依赖项且不重发。仅缺辅助监测，记录原步骤、通道、时段、原因和影响，必验充分可附注继续。必验缺证不得判通过，保留独立安全后续。缺页面绑定、必验或登记能力则说明停点，不能用回调或事后成功文字补标准覆盖。

交付本次 observations、步骤证据、阶段登记与报告，列明实际覆盖、缺口和停点。独立调用交付即返回，下一阶段由主入口决定。

## 按原稿执行和判断

在批次或主交互用例内提供 original_case.version 为 1.3 的原稿。每步绑定 step_id、action、operation 和 expected_result，保留指定的 target、value 以及逐项 result_checks。交互计划中 intent 对应 action。按原顺序执行，不从预期补出查询、刷新或重提。已见首行且必验充分即可交付。若原稿另列打开来源菜单、选择和再次查询，保留首查事实，分别核实选中值及第二次结果，未完成处明确停点。

- 计划中的 aiTap、aiInput 须由所选 SDK 在已绑定页面完成定位与动作，以 modelService.verifyHit 确认真实命中。read 只观察，不派发业务动作。业务项包含 id、area、target、expected，按适用情况提供 wait 和 compare。核对本次同屏唯一值及 aiAssert 原生判断，按项关联模型请求、SDK 执行摘要、原件路径及指针。保留原值不符的失败。未断言、歧义或证据冲突均不得判通过。
- 在 `result_checks` 的每个原生业务项或可见技术项中，用 `area` 和 `target` 标识区域与目标的稳定短名。需要限定读法时，可在同一项增加非空字符串 `read_hint`，例如 `{"id":"title","area":"编辑表单","target":"标题","read_hint":"只读标题输入框的完整可见值，保留空格和末位数字，排除计数器和正文引用。","expected":"样例 12"}`。查询及断言共用这段只读说明。不得将它用作目标名、实际值、预期、操作授权，也不得用它替换结构化的行、弹窗或控件条件。列表先核唯一行列，只忽略明确的视觉软折行。正文保留真实换行，截断或无法分辨时不猜测。
- `read_hint` 须与原稿逐项逐字一致，保留首尾空格。原生事实用 `read_hint_sha256` 核对实际传给查询和断言的 UTF-8 文本。原稿、计划和事实都未使用该项的旧记录仍可复开。仅有原稿或计划、提示变更或原生摘要缺失时，不得移用旧读值。
- 查询仅在画面匹配时按短名返回 `area` 和 `label`，分别对应计划的 `area` 和 `target`。目标数须为数值 1，`value` 只取可见实际值。拒绝时按本项的 `reason` 和 `native_trace` 查原因及本次请求，不保存任意响应内容，不重试消除歧义或不符。变更说明后须按新计划复核授权与来源，不得追认旧基线。
- 原稿业务字段为 `require_change: true` 时，计划与交互入口在本步首次实际操作前，对该字段按当前模型许可和额度进行一次原生读取。核实唯一目标、区域及指定行或弹窗。基线不可用时停止派发。完成获准动作后，核对同一对象和字段的新值及原生断言，将前后查询引用、原值和实际值保留在本次证据中。未发生变化、缺动作回执或跨尝试的读值不能证明变化，不重新提交。普通字段不增加操作前读取。
- 仅当计划中的 interactive 选择获准使用 recovery 为 relocate-once 的只读恢复，且尚未发出工具动作、无关联或确认写入时，才可在候选缺失时复核页面并重新查找一次。歧义、换页或派发不明时停止。不得用 Playwright 代点。
- 只有额外声明 expect 或 observe 才采集相应的辅助核验。辅助读值失败或无可归属响应单列说明，不能替代或否决原生判据。写入及身份保护继续有效。未升级的原稿沿用既有独立核验。
- 离线报告按步骤索引本次原件与授权范围内的回放。保留敏感原件在获准目录，不把完整 SDK 日志或模型请求并入日常报告。单独调用不依赖另一条探索路线。

## Interactive actor

在主流程的受控交互运行中，保留原步骤及执行顺序。由标准宿主逐个下发获准动作，在同一次观察内完成同页回读、整页取证和阶段交付。用所选包的 [交互适配器](../scripts/interactive.cjs) 或批次入口的同名导出。1.3 的非登录步骤由宿主调用 actor.verify(spec)，包括只读。spec 绑定本轮 case_id、branch_id、step_id、attempt_id、action_receipt_ref 和 result_checks。beforeVerify(spec) 须按宿主封存内容、当前授权和页面身份复核并返回 true。每次模型观察及断言前后均复核，不能用此前动作许可替代。旧步骤仍由宿主独立核验。原有 `runExplorationStage` 的静态计划、关联身份和恢复约束保持不变。

- 独立进程中，在加载 SDK 之前调用 `createInteractiveAgent({page,midsceneRoot})`。使用本机批准的运行目录，网页端及实际依赖 core、shared 适配版本为 1.17.7。原视口须已获准，禁止携带登录凭据、隐藏状态、调试输出和额外上传。登录在获准的无模型准备阶段处理。通过 SDK 自身的进程内文件日志目录和控制台回调隔离敏感输出，保留主流程审计及动作摘要。模型定位和实际动作均由该页面代理完成。
- `createInteractiveActor({page,agent,midsceneRoot,output,runId,beforeDispatch,resolveInput,verifyHit})` 绑定已有运行目录及本页。调用 `ready()` 校验，按序 `await actor.act(action)`，最终 `await actor.close()`。只传非敏的步骤号和本轮唯一动作号。动作提供 `step_id`、`id`、单目标 `intent` 和 `kind`。支持 click、hover、fill、press_key。fill 使用获准的非敏字符串 value 或由 resolveInput 按 value_ref 读取的获准内容，press_key 使用 key。
- 由宿主核实可见范围、批准、当前对象、监测及写入额度，`beforeDispatch(action)` 不允许时必须返回 false 或抛错。写入标注 write，其他关键目标可加 require_hit。SDK 执行前由宿主 `verifyHit(action,{x,y})` 只读确认 CSS 坐标命中当前唯一可操作目标，严格返回 true 才执行。核对后页面仍可能变化，结果未知保留停点，不重提。代理只防当前实例内重复动作号，跨页和重启沿用主流程防重记录。
- 多行输入按同一代理、运行号、case_id 与 step_id 传入连续的 fill、press_key（focused 为 true 且 key 为 Enter）、type_text 三个唯一动作。回车只沿用紧邻成功填写的定位，由 SDK 对当前焦点按键一次。此时 verifyHit 接收 {focused:true}，宿主须在授权和命中核验时确认仍是同一可编辑控件、预期内容、光标位于末尾且没有选区。随后 type_text 仅接受非凭据、单行、非空的 value_ref 输入，禁用 write，不额外指定 key 或明文。SDK 再次按语义定位，verifyHit 按 CSS 坐标核对同一字段、焦点、实际换行和末尾光标。采用 typeOnly 继续输入，不能用整段覆盖或将回车标作新定位。

- 保存 receipt.ref 对应的逐动作摘要和 sha256。保留本轮定位、调用时段、命中与实际执行痕迹，不落原始 SDK 录像、输入和回执正文。出错时保留可用的 error.receipt。工具返回与业务生效独立判定，SDK 身份和耗时不足以证明真实模型来源，需另核对本轮批准范围、模型来源与观察原件。

For live runs follow the [shared browser traffic rules](../../ui-test/references/browser-traffic.md).

### Shared monitoring in the stage entry

The main workflow runner loads the current UI_TEST_EXPLORE_ENTRY. A standalone call uses the selected explore package's same runExplorationStage. Both resolve the observers and classification rules in explore-chrome from the selected suite before running. No Chrome MCP action is dispatched by this adapter.

- Pass cases[].original_case with case_id, optional expected_result, and the original ordered steps containing step_id and expected_result. A case-wide no-error requirement applies even if the individual page step has no feedback setting. Use feedback.channels for approved selectors, kind and severity and feedback.source for a stable action ID. Unspecified channels use the suite defaults.
- For interactive aiTap supply interactive with selector, role and name_prefix. The stage sends chooseTarget a copy of the current step, binding, frame and visible candidates. Return one current uid and a nonempty basis. A changed document, ambiguous name or missing selection stops the step. The selected name goes to the bound agent. The chooser never supplies the action, readback or verdict.
- Pass observe.visible, observe.control, observe.frame, observe.response and observe.write as applicable. A write needs one approved aiTap, the natural response for the same object and the planned level. For a negative branch use level rejected and required ["unchanged"] with a fresh rejection message and accepted=false. An unknown outcome stops dependent actions. A later response can be attributed to the original step only while the same request and document are identifiable. Preserve the original timeout.
- action_actor identifies the executor. midscene means the constructor matched the loaded @midscene/web/playwright export resolved from the caller or midsceneRoot. It proves neither remote inference nor model authorization. Other injected adapters are midscene-substitute. aiQuery has observation_actor and no action actor. A legacy callback supplies external facts only. Inspect original model evidence separately before accepting the route.
- Inspect monitoring.feedback and monitoring.technical, readback.document, observed page or control values, findings and attempt_progress in observations. A safe successful read may continue despite a process finding. Never repeat an uncertain write. The stage summary describes this sample only. A digest checks consistency of the local projection, without attesting a trusted host. Screenshot proof and the model viewport are separate.

### Run a confirmed page action

Use the caller's installed `PlaywrightAgent` from `@midscene/web/playwright`. Supply the current authorized page and an ordered `steps` list. The runner binds the agent to that attempt's page. Model input is the SDK's original business viewport. Obtain authorization for everything visible there before starting. Keep credentials and private values out of the step plan, which is archived. Restore an authorized login outside the model if credentials would be visible. Local screenshot masks apply only to the report.

```js
const { PlaywrightAgent } = require('@midscene/web/playwright');
const { runExplorationStage } = require(pathToExploreSkill + '/scripts/exploration_stage.cjs');
await runExplorationStage({page, PlaywrightAgent, runId, outputRoot, cases:[{
  id:'open-form', usesStagePage:true, steps:[
    {step_id:'menu', phase:'test', operation:'aiTap', action:'Expand the Forms menu',
     target:'Forms menu', expect:{selector:'#form-link',visible:true}},
    {step_id:'form', phase:'test', operation:'aiTap', action:'Open the new form',
     target:'New form', expect:{selector:'#new-form input[name=title]',visible:true}}
  ]
}]});
```

Start a menu test with the menu closed. Pick a postcondition that becomes true because of this action. For field tests with a verified starting route, a `goto` or `click` may be a separate `preparation` step. A scripted comparison click uses `phase:'control'`. An `aiQuery` observation can follow it as a separate step. The report keeps that click attributed to Playwright. Use `aiTap` or `aiInput` for tested actions. Each `expect` has a unique CSS selector and exactly one expected `visible` boolean, `value` or visible `text` string. For passive evidence add `observe` with the control, visible result or required response for this step. An `observe.visible` or `observe.response` assertion can stand alone. Its listener is established before the single authorized action. For submissions or unknown writes retain the existing explicit write-state callback contract below.

### 关联审核、接续与纯读

在同一次 `runExplorationStage` 调用中按调用方、被调用方、后续独立例的顺序列出实际用例。前两例均使用 `usesStagePage:true`、`dependsOn:[]`、唯一的 `id` 和 `packet_id`，保留原 `branch_id` 与 `attempt`。提供同一 `target_url`、`session_guard`（当前身份的 `selector,text`）及 `approval_ref`。在调用方给出关联约定。下面是合成示例，按钮、对象、范围和状态应取自本次已批计划。

```json
{
  "linked_call": {
    "packet_id": "P-B",
    "resume_step": "A10",
    "object": {"selector":"#id","text":"T-02"},
    "state": {"selector":"#state","text":"待审核","after":"已审核"},
    "permission": {"selector":"#permission","text":"审核通过","after":"发送"}
  }
}
```

- 主例先执行到接续步骤之前，再执行清单中的被调例。只有同一对象、真实前序记录、身份、状态、授权和接续证据均得到核实时才执行接续步骤。只核对页面事实时用 `operation:"read"` 配合 `expect` 或 `observe.visible`，无需模型动作。
- 关联写入沿用本套件 Chrome 的 `write_guard`、单次业务额度 `max_actions:1` 和 `risk_level:"r2-ui-write-test"`。将原 `verify` 作为 `observe`，原按钮定义作为 `business_target`，用 `phase:"test",operation:"aiTap"`，`target` 填按钮名称。业务行先核对来源和唯一行，再用本轮可见区域、对象、状态与按钮作为 SDK 定位提示。禁止将脚本定位结果代为点击。保持 SDK 截图原尺度，原页面和提示都须在允许披露的范围内。
- 审核中先点通过再确认时，在同一写入步骤设置 `confirmation:{selector:"#confirm",name:"确认审核",empty_input:"#reason"}`。每个界面动作各自记录回执，确认前独立核实原约束、空原因和唯一确认按钮。任一回执不明均保留原额度并停止依赖发送。仅 `write_guard.display` 显示不符而业务已核实时保留差异，允许继续。
- 同一页内受批的非写入 `aiTap` 切换文档时，提供明确的同源绝对地址 `rebind_to`。页面变更后先核对当前文档与身份、原对象和前序事实，再独立读值。切换到不同浏览器目标、不可识别的地址或无法核实的对象时停止。
- 传入只读的 `authorize({run_id,approval_ref,plan_sha256,object,step_id})`，由获准调用方核对原范围及剩余额度。恢复与边界核对时可能没有当前步骤。只有明确返回布尔值 true 才继续。该回调不授予许可。中断用 `signal`，收到 `paused:true` 后保留原目录、浏览器目标及运行号，用原计划、有效授权、未触发的信号和 `resume:true` 重入。先只读核对，再接续未执行部分。已封存报告只读。缺少有效回执时禁止补点确认、另立新运行或改名重提。后续独立只读例声明 `dependsOn:[]` 与明确同源 `target_url`，在新顶层窗口执行。

### Callback compatibility

Use callback compatibility only for clearly labelled external observations. A callback cannot establish standard monitoring, operator identity or a passed standard exploration. For a new approved exploration, use ordered page steps above. Wrap a legacy batch inside its normal Midscene Playwright fixture. Supply the existing Python runtime, the governed output root, a fresh run ID and the complete ordered checklist. One callback corresponds to one case. Choose the page and context per the approved packet. Specialized explorations supply their own case callbacks to the same entry.

For a batch containing writes, provide `page` from the fixture's authorized Playwright BrowserContext. Give every case `dependsOn` (earlier case IDs, or an empty array for independent cases) and `usesStagePage: true`. Implement `run(record, stop, capture, page)`; bind locators and Midscene operations to that invocation's page. Never capture a prior page or agent in this callback. Existing closed-over read-only callbacks remain supported for uninterrupted batches.

When a submitted write has no deterministic result, call the awaited capture with the original step ID, action, `write_state: 'write_outcome_unknown'` and the unknown observation. Alternatively capture the scene first and call `record` with that step ID, action and write state. Let the resulting stop propagate. Serial fixture actions must finish before reporting their outcome. The original attempt remains blocked for confirmation. Dependent cases and repeated attempts wait. The runner opens a separate top-level Chromium window in the existing authorized context for each declared independent case. It checks the source and new window IDs before invoking the callback and records them in browser_window. When the browser cannot prove the new window, the case waits. It withholds callbacks that cannot establish independence and accept a fresh page. Review the original identity, screenshot and read-only result evidence before any separately authorized resumption. Never repeat the submission to determine its outcome.

If `record` first reports the unknown write, the fixture captures the masked active page at the stop boundary unless that step already has an unknown-scene capture. Provide a page only within its authorized capture scope. Set `captureUnknown: false` on a case whose scope excludes that screenshot. This applies to explicit unknown moments and steps with unknown write state as well as automatic capture. An independent case waiting for a verified window has zero attempts in both the event files and the rebuilt catalog. The report retains the specific reason for a missing image when the page or capture permission is unavailable.

```js
const { runExplorationStage } = require(pathToExploreSkill + '/scripts/exploration_stage.cjs');
const delivery = await runExplorationStage({
  runId, outputRoot, python, nativeReplay, // Optional existing local replay file
  cases: [{
    id: 'read-row', attempt: '1',
    planSource: __filename, // Project-local module defining this callback. Its loaded project imports are retained.
    dependencies: [], // Additional project-relative JavaScript or JSON plan dependencies loaded dynamically.
    run: async (record, stop, capture) => {
      const visible = await aiQuery('string, visible title of the target row');
      await capture(page, {step_id: 'inspect', action: 'Inspect target row'}, {
        point: 'query', object_ref: 'Reviewed target row', observation: visible
      });
      if (visible !== expectedTitle) stop('Target row title differed');
    }
  }]
});
```

The query above illustrates a read-only case. Only use approved operations and sanitized observations for the actual packet. Call `record(step)` immediately after the observed action or state. Each step carries `action`, its actual observation in `actual_result`, and optionally `step_id`, `expected_result`, `status`, `reason`, `key_reason`, and an ordered `images` list. Use the capture callback for stage images. It records the owning run, case, attempt and step, the masked original's SHA-256, and an independent capture receipt in the run’s images directory. Provide an existing replay file if the native runtime has finalized one. Preserve diagnostic replays produced later in the native runtime's own output.

Return report_url, observations, step_evidence and stage_record. next_action is a compatibility hint only. Stop after this delivery. A declared stop returns a review handoff with the remaining cases recorded as unexecuted. An unexpected executor exception publishes collected observations first and propagates the error with `error.delivery`. A missing report is a delivery failure. Keep each run's observations and returned paths under its own directory. Opening the report or reviewing existing observations requires no model or browser execution.

Use distinct `attempt` strings for separately authorized attempts at one case. For a known checklist, pass `plannedSteps` with `step_id`, `action` and optional `expected_result`. A callback that stops before a known step can call `stop(reason, stepId)`. Its remaining planned steps are unexecuted. Missing observations without a confirmed stop boundary have unknown outcomes. Archive redelivery verifies the capture receipt and image digest before publishing. Preserve the run directory with its images and receipts. An explicitly missing capture retains its local reason.

To redeliver an archived exploration, run `python scripts/publish_observations.py --archive <run-directory>/observations.json` from this skill. When publication stopped after saving the observations, this command derives the missing step index from the saved attempts before returning the report. It preserves the original observations and reuses an existing index. Return the URL and step index from the delivery.

Call the third callback argument at the actual observation on the authorized Playwright page. Use `pre_submit` after checking the filled fields, `receipt` after observing a meaningful acknowledgement and `final` after verifying the target result. Capture `timeout` when a wait ends without the expected result. Use `failure`, `blocked`, or `unknown` for the actual observed exception scene, leaving earlier routine views ordinary. A synchronous UI may expose only the final state. For `author`, supply a nonempty `reason`. Repeat calls with the same step ID and action to keep multiple pictures on that step. Use `ordinary` for routine navigation. Configure the case's `maskSelectors` for sensitive text, fields and images in the approved page; password, marked sensitive, payment number and one-time-code fields get standard masks. Only pass reviewed, nonsensitive object labels and observations. By default each recorded observation captures a locally masked full document. Explicit fullPage false is supplementary only. A missing masked capture carries a reason.

同一尝试中的截图以对象、观察时点和业务状态归组。同一动作留下多图时，显式传入相同的 `object_ref`、`point`、`state_ref`（默认用 `observation`）；区分同类事件的多次发生时传 `moment_ref`。作者实际核对画面后可用 `preferred` 指定本组代表图。能读出对象与状态的图标 `support="direct"`（默认）；只提供上下文的图标 `support="context"`，保留在索引。只有回执本身满足用例目标且画面足以证明时，才给该图填写 `final_goal`，记录具体目标。后续状态变化另行记录。

### 单步接手许可

仅在该步明确允许打开已知低风险面板时，为 `phase: "test"` 的 `aiTap` 声明以下许可。将目标的可访问名称填入本步 `target`，并将 `expect` 设为同一面板可见。

```json
{"takeover":{"permitted":true,"step_id":"open","risk":"low","kind":"expand_control","selector":"#options","no_effect":{"selector":"#panel","visible":false}}}
```

`expand_control` 适用于关联面板已存在、控件有 `aria-controls` 和 `aria-expanded` 的按钮或组合框。原生 details 的 summary 使用 `expand_details`。两类都要求唯一控件和唯一面板，且在原动作前和受阻后均观察到关闭状态。超时、控件变更、风险或写入结果不明时停止依赖步骤。提交、值未知的选项和需要接口响应核验的操作均不接手。首次现场和接手后回读在同一步中分别保留。首次回读、截图、接手前核验、低风险展开及最终回读沿用原观察区间。核对 first_attempt 与 takeover 的执行方、两次调用回执、独立回读和反馈动作时间。若监听中断，保留缺口，不能仅凭面板最终可见判定全程无异常。

## 同一步的字段、页面和接口核对

从 [step_observation.cjs](../scripts/step_observation.cjs) 导入 `observeStep`。将其用在探索回调的当前页面，传入本步检查和只执行一次的原动作。只有用例明确要求接口结果时才声明 `response`。下面的选择器、业务 ID、接口路径和断言值须替换为已核对的本例条件。

```js
const observed = await observeStep(activePage, {
  control: {selector: '#owner-form [name=department]'},
  visible: {selector: '#receipt', text: '已选择'},
  response: {origin: expectedOrigin, pathname: '/choose', method: 'POST',
    object: {source: 'json', key: 'departmentId', value: approvedDepartmentId},
    business: {key: 'accepted', value: true}, timeoutMs: 3000}
}, performAuthorizedStep);
record({step_id: 'choose', action: approvedAction, ...observed});
if (observed.status !== 'passed') stop(observed.actual_result);
```

- `control` 只读指定控件、显式关联标签及最近的表单或弹层，给出角色、可访问名称、标识和选中等状态。控件缺失、不唯一或没有实际标签时记录缺口。占位文字不能作为标签依据。仅使用本例可留档的字段、文字和对象值。
- `visible` 核对唯一可见元素的文字，允许短暂等待页面呈现。查询时核对实际条件和包含目标身份的结果。要求变化时加 `require_change: true`，保留唯一可见文字或缺席状态作为基线，旧结果不能证明变化。纯页面预期省略 `response`，报告显示“接口无需核验”。页面与接口各自保留结论。失败或证据不足时停止依赖步骤。
- `response` 默认核对当前页面主框架，Chrome 传入已独立绑定的子框架时只核对该框架。动作前开始被动监听，直到本步 response.timeoutMs 原时限结束，包括工具返回后才发生的自然请求。即使首条响应成功也要排除同一时段的重复请求。异常和超时均解除监听。使用已确认能识别该业务动作的来源、路径、方法以及唯一对象键（URL 参数用 `query`，JSON 请求体顶层字段用 `json`）。如果同一签名也可能来自后台任务，没有可靠归属时记录“接口证据不足”，不要使用这一签名认定成功。多个匹配请求、缺失、超时或业务字段不可读也记为不足。
- 成功需 HTTP 成功且 JSON 顶层业务字段与用例预期类型、值均相等。当前实现只支持明确的标量断言；不发布完整请求体或响应体。回调结束总会卸载本次监听。禁止为了捕获响应重做动作、补发请求或拦截流量。

Use Midscene on the approved business page with its full, unmodified viewport. Keep the screenshot shrink factor at 1. The model receives everything visible in that viewport. Confirm that the entire view is in scope before calling the model. Report masks apply only to the local Playwright capture. Never send the local masked PNG, a cropped locator image or a reconstructed page to the model. A local capture receipt proves what the report displays. On an approved public sample, compare the hash of the SDK screenshot bytes with the image digest from the selected model request. Keep request bodies and authentication out of reports.

For failure, blockage or timeout, record the observed state and capture the same step on its bound page before teardown. Pass the next unexecuted step to `stop` when known. If the callback unwinds unexpectedly, the stage attempts a fresh viewport capture before it closes a continuation window. An interruption with no identified business step gets its own entry. When the page is already closed or capture fails, retain the observation and the specific capture limitation. Earlier routine images remain ordinary.

### 本地整页与定位视口

在获准取证的同一业务页运行。步骤可用 `business_object` 指明非敏感对象。页面内滚动容器需要露出目标时，仅在确认滚动安全且允许的计划内提供 `reveal` 的唯一选择器。先保留现场，再滚动补图。每次核对原步骤、对象、尝试、时点、字段与整页上下文。操作返回时的画面不能直接当作最终成功。失败或超时保留停点，缺证按原原因单列，未执行不取图，不重复发送。

已确认使用测试数据的 Web POC 保留业务原图、实际值、预期和反馈原文，含网页自带星号。每个时点均核对完整任务、人员、接收人、邻行与屏外内容。发生附加遮挡、裁剪、错时点或对象不可辨时，拒绝当前画面的核验。审核人和发起人同名时，以记录号和可用身份依据区分，没有依据则标明不足。按原时点保存已消失提示的原文与缺图记录。只读补拍限原授权的同对象、同版本、同结果，保留原缺口。

标准入口在已批准的实际页面上提供本地适配器 currentPoc(page) 和 credentialFree(value)。前者独立复查项目、测试来源和环境，返回 {poc, surface: 'business'}。后者在本机检查业务文字、读值和提示，只有与认证材料隔离时才返回 true。先在获准的本地登录路径完成认证。页面来源或认证隔离不明即停，不得外送、记录原始认证信息或重提结果未知的写入。业务整页按需核查，原稿指定必验的现场原图和补拍图须以 reviewPage 核实。受控原图与图文只用于许可内的交付和复核。

由工作流交接或在独立 runExplorationStage 中提供已核对的 poc、consent 与当前页步骤。仅在模型可见范围获准时提供当前业务视口和必要输入。业务原图不应用用例级或项目遮罩。 只读补拍 revisitStable 也需提供上述适配器。历史材料保留当时可证事实与遮挡。未声明 POC 的旧项目继续遮盖标准敏感字段，其他敏感内容须在计划中设置 `maskSelectors`（Midscene 用例级，Chrome 步骤级）。仅在对应视口另有许可时设置 `capture_viewport: true`。Chrome 的 MCP 原视口保留其独立工具回执，适用安全画面限制。Midscene 的本地辅助视口不证明模型实际接收内容。模型输入仍用获准的原始视口和既有范围，不向模型提供整页。若原视口包含未授权数据，停止对应调用。报告里的整页标识只表示来源和初步完整性，实际内容需看图复核。

### 整页故障与当前用例停点

探索逐步尝试整页取证。已证事实充分时，保留辅助图故障并安全继续，提交前和关联步骤适用同一规则。只有后续操作会破坏唯一必验现场时才为缺图暂停。核图时提供本机 reviewPage。回调接收按本次证据范围采集的原图 original、图像身份 image、日志 metadata 及独立 business.observation 与 business.readback，禁止把业务字段展开到日志参数。现场查看原图，逐项对照同页回读、实际对象、时点及可辨内容。返回核对过的 capture_id、sha256、step_id、object_ref、point、readable 与简短脱敏的画面依据 context。只有布尔结论、尺寸或摘要不足以放行。定位视口单列。任何回调均不得触发业务动作、扩大可见范围或向外发送原图。

若本步出错，repairPage 可在原页暂停期间修复本地采集配置并返回简短脱敏的 repair 依据。执行器在同一文档内重新采集一次，保留原件、原故障、修复时间和新图，复查仍不满足时保留缺口，按必验事实与后续操作判断能否继续。弹窗确认前也要保留原现场，瞬时回执不得以后图替代。写入次数、授权与原读值单独保留，不得通过重复派发补图。已完成独立核验的读值不会因截图故障而撤销。

只有原计划允许只读重访的稳定详情才能给步骤声明 revisit。提供既有许可的 permission_ref，并用 object、version、result 各自唯一的 selector 与确切 text 核对对象、版本及结果。对象值须等于 business_object。仍须同页独立核实这三个可见值。可安全重访时保持截图待补和报告质量缺口，允许继续。仅在下一步将破坏唯一必验现场时暂停本例，依赖项等待，明确独立项在新窗口串行执行。未经证实的未知写入优先按原流程停止，不得重提。

### 离页后只读补拍

只对已获准安全重访的稳定详情声明上述 revisit。对象、版本、结果各用唯一可见的 CSS 选择器。原时点专属或瞬时画面不得声明重访。原用例或步骤的 evidence_required 为 original-page 时，该时点画面是唯一必验证据，应在原页完成画面核对。缺失即证据不足，回读值另存。对短暂提示、回执、原时点画面、未执行步骤、不可核实的版本和未知写入不作替代。

现场已离开且采集问题已修复时，仅执行方从 [exploration_stage.cjs](../scripts/exploration_stage.cjs) 调用 revisitStable。输入 output 为原运行目录，repair 为修复依据，python 为当前套件解释器，reviewPage 沿用原图核查，另传 grant 与 openReadOnly。宿主必须先查验当前身份和原只读授权仍有效，核准同一详情 URL 不产生业务写入。grant 传 role 为 executor、原始 permission_ref、url、stage、run_id、case_id、branch_id、attempt_ref、step_id 和缺图 request_id。字段不是授权本身。openReadOnly 只可按核对后的地址，以对应执行路线打开一次同许可详情并返回其 Playwright Page。不提供提交、操作重放或主动业务请求。禁止以报告或独立校验方身份操作。重访器只支持原地址的主文档，页面需保持可核对。同页读值、原图和画面核查任一不符即保留缺口。

新图、回执和 revisit-请求号.json 追加到原阶段，保留 observations.json 和首次交付。交回 execution-report 以保存的原件重建，核查新版本、首次缺图、修复、实际补拍时间和适用范围。不把补拍时刻作为原时点。

日常探索报告可直接交付。业务复核和格式复核分别按需请求。通过所选套件的 `execution-report` 用 `review_status(stage)` 查看原阶段的版本、范围和意见。需要新增复核时，用 `request_review(stage, roles)` 仅登记所需类别，业务用 `['business']`，格式用 `['appearance']`，两项都要时传两者。登记不派发代理。未请求项不自动启动，也不计通过或失败。查看和刷新不重复派发。

探索补图、改判或重建后，复用同版同范围的有效意见。只标明实质变化导致的失效范围和原因，按需复查受影响部分。正式报告重建和明确要求双检的交付仍须有两份适用意见，由互不交流判断的独立新上下文分别核查。缺一份就不能称双检通过。复核人只读原件，不操作业务。复核状态不改变业务判定。

### 按字段核对当前视口

交互式 Midscene 宿主可在执行器创建参数中提供 `prepareNativeView({step_id,case_id,result_id,tool})`。使用前核对 [交互入口](../scripts/interactive.cjs) 的 `nativeViewVersion === 1`。回调只从受信宿主接入，运行包和步骤不提供实现。未配置时沿用原生观察流程。

[原生观察](../scripts/native_results.cjs)在每项获准的 `aiQuery` 和 `aiAssert` 前分别准备视口，包括变更前的查询。回调只按本用例、本步和本判据定位已有业务页的可见区域，必要时由同一 Midscene 执行者在许可内滚动。禁止改值、点击、重放、跨页、扩大可见范围或另发模型请求。瞬时提示须保留当时现场。无法确认视口时抛错，成功时不返回值。准备后重核当前授权、页面及动作归属，失败停止本次派发，保留已完成的原生事实。写入未知仍需只读核实，禁止重提。宿主定位、整页图、辅助读值均不能替代原生查询和断言。

准备前固定业务对象、标签页、地址和文档，准备完成及发送画面前复核。相同地址重载、页面或对象变更均停止本项。只有受信宿主明确报告 `E_MIDSCENE_VIEW_UNAVAILABLE`、当前项为辅助技术项且授权、对象及页面检查仍有效时，才可登记此项未执行并继续下一项。普通异常和必要业务项缺口仍据实保留。

### 瞬时回执的同帧核验

仅对已获准的 v1.3 交互式 Midscene 步骤启用。步骤的最后一个动作必须是本次真实派发的唯一写入，首个必验业务项明确指定 `wait: "receipt"` 和 `source: "midscene-receipt"`。创建或编辑还可声明第二个实时业务项 `wait: "direct"`。主入口分别交接同一写入的两个判据，提示核验结束或采样失效后先解冻，再对实时值重新取景。不可用时保留缺项，不从后续页面补即时结果。

收到本次写入的即时信号后，由绑定的 Midscene SDK 1.17.7 调用 `freezePageContext`，现场采集登录后获准的业务视口。冻结期间不滚动或切换目标。仅允许本次判据的 `aiQuery` 与 `aiAssert` 分别使用这同一帧。每次派发都要重新核对授权、页面与文档、对象、动作回执、用例、步骤和尝试，并核对实际送往模型的图像。查询和断言仍须分别留有本次 SDK 执行及模型请求依据。

取样前后核对当前动作、文档及提示节点。提示消失、换节点或等候超时后不补拍。若起初没有可用的监测通道，可在写入后立即采集一次授权视口，独立核验新提示并保留监测缺口。采样完成后提示自然消失，仍使用本次原帧。

核验结束或中断均须解冻。拒绝外部预先冻结的上下文、其他尝试的画面和报告截图。即时信号本身不能证明成功。帧或关联依据缺失时保留缺口，不得用后续画面补作当时提示。

### 同次取得可见读值和原生判断

非即时项可在原稿与计划中同时指定 source 为 midscene-assert。提供明确的 area 和 target 短名，长读法仍归 read_hint。SDK 1.17.7 的 aiAssert 公开观察仅返回所见业务字段的 JSON，包含 area、label、controls、ready、value 及要求的行、弹窗或控件条件。不要求解释或推理。缺少实际值、只得到布尔值、非结构化文字、对象或判定冲突时保留缺口，依既有许可处理后续核实。普通查询后断言仍可用。变化要求仍核对动作前基线，即时反馈仍按同一现场帧核实。每次实际请求均沿用授权与限额。

### 交互式串行任务的原生创建接续

沿用主入口的 resume_create 和同任务的原始许可，完成创建后先独立查回原对象。在只读步骤中断时，留原始运行号、派发回执、原文标题、稳定标识、可见账号、原始业务断言和停点。核对一次自然受理、原生标题实值及原件归属，原件缺失或冲突不得继续写入。只读核实当前对象、入口和许可。编辑前核对稳定身份。接续只保留原计划允许的共同准备和未完成后缀，步骤与 1.3 原稿同步筛选，整例均已完成时移除该例，剩余步骤的预期、分支和操作不变。执行包重审和重新登记不得恢复额度。
