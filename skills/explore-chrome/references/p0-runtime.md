# Chrome P0 runtime and receipts

## Native snapshot checks

Chrome supports structured checks and `codex-snapshot`. Only Midscene can
apply and attest to `result_checks[].read_hint`. Check the complete original
and execution plan before opening a case or dispatching any action. If a
hint is present, stop and report the unsupported constraint. Do not strip it,
switch routes automatically or create a digest from the requested text.
Hosts calling the actor directly must check the whole plan before `act`.
A later `verify` cannot inspect future checks at the time of a prior action.

For a reserved, same-document click, a reviewed host may supply the synchronous
`navigationHash({pageId, actionId, stepId, caseId, write, fromHash})` callback.
Bind the exact destination fragment to that action **before dispatch**. Resolve
dynamic IDs only from previously verified object evidence. Return `undefined`
for an ordinary click. Never approve an arbitrary observed URL or derive the
destination from the post-click location. Keep these rules in the approved host
files. They grant no additional write, redirect or independent navigation.

Wait for the destination's business controls within a deadline in the host's
`afterAction`, keeping the current account and project verified. The actor checks
the same page, document time origin and full URL including the declared fragment
before collecting results and around snapshot review. With no declaration the
original URL must still match. Immediate receipt capture retains the original
document and URL. A wrong destination, drift, revocation or unknown write stops
dependent work without replay.

For Chrome P0, the ordered case and interactive route can work without a second business verifier. Keep browser identity, monitoring, approval, write accounting and original-page protection active. Use only the actual official MCP from the authorized host. The runner validates declared host, capabilities and returned identifiers. The host must preserve the real tool call log. A self-declared source cannot establish tool provenance.

1. From the original business step and a current snapshot, identify a named region, field, complete row, dialog or owned option. Record the business reasoning. Use `target: {strategy:"semantic",area:"Filter",role:"button",name:"Search"}`, `verify: {native:true}`, the approved `risk_level` and `result_checks: [{id:"site",area:"Result",target:"Site",expected:"天津"}]`. Use the original expected value and source. Bind any same-version case as usual. Keep the original action, timing and number of searches. Do not invent a query to obtain a second observation.
2. For a row supply `row` as its full array of accessible cell names. For a dialog supply its `dialog` name. For an iframe retain the approved `verify.frame` binding. Name an accessible input to read its value or a named container with a single text child. Add `require_change:true` for a required fresh transition. An unchanged status or alert cannot prove a new operation. For native selection use `action:"select"`, role `combobox` and the exact option name as `value`. Verify the selected field and the two results separately when two searches are required. A missing option allows one more observation before dispatch and no repeated action.
3. Use `bindChromePage(browser,{pageId,url,timeOrigin})` and the reserved `runChromeCase({project,output,plan_sha256,bound,tools,host,call,reviewPage,chooseTarget})`. Supply the project root, actual tool names and `host:{source:"chrome-devtools-mcp",version}`. In a batch pass these to the batch entry. The optional chooser receives only approved content and returns `{uid,basis}`. It cannot change operation or acceptance. Retake the snapshot before dispatch and retain the current UID. Use `evaluate_script` only to check document identity and hit visibility. Recheck the live target and authorization. Use official `fill` or `click` once, then a separate `take_snapshot`. A read observes the specified state directly. Reconcile receipt, observed field and original expectation through the [native implementation](../scripts/semantic.cjs). Each recorded value references a sealed JSON fact and its actual excerpt.
4. For an approved interactive step use `createInteractiveActor` with `project,output,runId,host,beforeVerify` and the usual page and action controls. Supply the approved semantic target to the chooser. After the last subaction call `actor.verify({step_id,case_id,branch_id,attempt_id,operation,action_receipt_ref,result_checks})`, including binding metadata when applicable. Use the actual last receipt. For a read, omit that receipt. A missing observation or stale signal leaves a gap. A genuine mismatch is retained. An optional `verify.auxiliary` field check (selector and before_text) is diagnostic only.
5. Keep the existing write approval, response identity and one-use allowance. Native writes are limited to an approved row button with exact identity and a fresh attributable acceptance or rejection. Stop on unclear effects or deviations. For this narrow acceptance check use an exact, new business status or alert from the [supported messages](../scripts/native_effects.json). Processing, diagnostics and other result levels cannot certify acceptance. For an expected rejection include a separate business result check named `unchanged` on the original object's relevant state field with the approved complete row, area, target and baseline value. Verify that field in both snapshots. Set `verify.write.state_field` to the approved state label (default `State`). The field must share the button’s exact row, area and dialog. The identifier itself does not prove that a write had no effect. A status cell in the full row may repeat the actual baseline of the approved state field. Without proof of no effect, leave the case unresolved. Passive observation uses the approved request identity and time window. On a contradictory attributable response, check the same receipt once more by snapshot within current permission. Keep both observations and the response. Never retry the write. Other protected flows retain their original guards. Lack of an attributable interface result stays explicit. Return the original case and selected stage delivery after publication. Only the main workflow decides on another stage or round.

## Special exploration paths

**实际入口。** 路径首段表示包名，从所选主包用 `python scripts/ui_test_suite.py resolve <包名>` 返回的绝对 `skill` 目录替换。主工作流批次用 `require(exploration_handoff.batch_entry)`。独立批次从 `ui-test/scripts/chrome_batch.cjs` 加载同一模块，设 `main` 为所选主包绝对目录。

```js
const path = require('node:path');
const {runChromeBatch, inspectChromeBatch} = require(path.join(main, 'scripts/chrome_batch.cjs'));
```

- 独立 `prepare` 只预留计划。沿用返回的 `output`、`run_id`、`approval_ref`、`plan_sha256`，还须有本批获准的原 `packet` 文件及 `packet_sha256`，所选 `explore-chrome` 与 `explore` 目录分别为 `child_skill`、`observation_skill`。缺绑定先停，不能自填摘要作为授权。主入口已有交接时原样消费，不再预留。
- 仅在批准和前置齐备后调用 `runChromeBatch({handoff,browser,call,tools,official_guides,chooseTarget,reviewPage})`。封存后只用 `inspectChromeBatch(handoff)` 读取。单例从 `explore-chrome/scripts/chrome_step.cjs` 加载 `runChromeCase`。批内由批次执行器调用，不能抽出重跑。`explore-chrome/scripts/chrome_page.cjs` 导出 `bindChromePage`，需要传统核验时使用 `ui-test/scripts/observer/step_observation.cjs` 的 `observeStep`。`explore/scripts/step_observation.cjs` 兼容导出同一函数。

**先判断能否绑定。** 批准前能按规则生成的完整名称，核实本轮日期与唯一性后冻结。绑定后从本次来源读取的编号、名称与状态可只读消歧。获准的查询可取当前来源值，但关联写入不能用查询或候选 UID 替换预先批准的对象。核对 `linked_call.object` 以及每步 `write_guard.object.text` 与 `verify.response.object.value` 一致。仅当完整名称就是贯穿页面、自然请求、响应及写入记录的稳定标识时才可用它。受保护的行还须明确要求匹配对象及状态。

若唯一必需的写入编号在提交后才产生，当前入口不支持回填封存计划。整批依赖它时在首个写入前停下，不能猜编号试点。已有独立获准的创建时，只读核实原结果，交回原件、已用次数与剩余范围，不重复创建或补做未知写入。

派发前按 [本轮准备](#prepare-the-current-round) 核对已保留的计划、原步骤、本页官方 MCP 工具、网页反馈与技术异常监测、写入授权与防重记录、Playwright 页面绑定、文档与框架身份核对、被动监听、原件登记与阶段报告能力。由官方 MCP 操作，Codex 依据同页最新快照作原生断言。Playwright 二次业务回读按需使用。原稿明示的核验、必要查回、写前保护和非原生步骤的原检查仍须执行。P1 仅对获准补探执行这些步骤。

- **动态目标**（如刚创建的行）按 [行与按钮归属](#row-actions-and-unique-buttons) 比对本次来源、完整身份与当前状态。需先查询时沿用 [原步骤与子动作](#parent-steps-query-and-confirmation)。不可仅凭同名或行号操作。
- **交互式**选择按 [当前快照](#current-snapshot-choices) 在原 `runChromeCase` 或 `runChromeBatch` 使用 `chooseTarget`。只返回当前 uid 和依据，实际动作仍由官方 MCP 在重验后执行。歧义或候选失效停在派发前。
- **关联用例**按 [调用和返回](#linked-cases) 在同一批次绑定 `linked_call`、原证据与接续点。清单中的同次审核只办一次。[中断恢复](#interrupted-linked-work) 先重验对象、结果、权限与余量。

对象、授权或写入防重无法核实则不派发相关动作。[写入结果未知](#confirm-one-business-write) 停止依赖项且不重发。仅缺辅助监测时按 [覆盖与恢复](#coverage-and-recovery) 记录原步骤、通道、时段、原因与影响，必验充分可附注继续。必验缺证不得判通过，保留独立安全后续。缺页面绑定、必验或登记能力则说明停点，不能用事后成功文字替换执行回执。

按 [原件交付](#return-the-observed-result) 核对步骤、双通道实际覆盖、缺口、停点、登记及报告。独立调用交付即返回，下一阶段由主入口决定。

## Prepare the current round

Use the plan already reserved by the main workflow handoff. To start a standalone round, use the same selected suite and the project's local data root.

```text
python scripts/publish.py --suite MAIN --project PROJECT prepare PLAN.json --approved-sha256 SHA256
```

The approved bytes name `run_id`, `case_id`, `branch_id`, `attempt_ref`, `approval_ref`, `target_url` and ordered `steps`. Each step has `step_id`, `intent`, `action` of `read`, `fill`, `select` or `click`, `expected_result` and `verify`. Set the exact `value` for a fill. For a submission in the approved flow use one click and its required result. Optional `stopped_before` identifies the first step outside current authorization. For legacy actions supply at least one scoped UI check in `verify`, a `control` with `selector` and expected `label` or `value`, or `visible` with `selector` and exact `text`. Add `response` when a natural action response must be checked using the selected suite's `step_observation.cjs` contract.

For a standalone batch, put `case_id`, `branch_id`, `attempt_ref`, ordered `steps` and optional `stopped_before` in each entry of an ordered `cases` array. Keep `run_id` and `approval_ref` at the top level. Supply the approved `target_url` at the top level for all cases or override it in the applicable case. Preparation saves the approved plan hash independently. Before opening the page, check the reserved plan against the preparation result's `plan_sha256`.

## Current snapshot choices

### Monitored interactive actions

For a reserved multi-action workflow, the host may load `createInteractiveActor` from the selected [P0 entry](../scripts/chrome_step.cjs) or [interactive adapter](../scripts/interactive.cjs). Use it only inside the workflow's approved step, with both monitoring channels and the approved assertion method. Existing reserved cases continue with `runChromeCase`. An actor receipt proves only the tool action. It cannot establish a business result or generate a stage report on its own.

- Pass the already bound Playwright `page`, official `pageId`, tool inventory `tools`, official `call(name,args)`, `runId`, `chooseTarget`, `beforeDispatch` and a controlled `resolveInput` for referenced input. Call `await actor.ready()` before use. The actor compares the page URL and time origin in memory. Establish a new verified binding on a different tab. Keep all authorization, record ownership, effect reservations and cross-case references in the original workflow.
- Use serial `await actor.act({id,kind,intent,...})` for each approved click, hover, fill or press_key. Give each action a unique ID. Use a key only on the selected, focused control. For a confidential fill pass only `secret:true` and a local `value_ref`. Never put private values in the plan, selection basis, host logs or references. Keep snapshots and returned text within the authorized in-memory boundary. The host retains opaque short receipt IDs with their controlled originals.
- Codex selects a unique current object via `chooseTarget({action,pageId,snapshot})`. Return `{uid,basis}` with a safe explanation, or null. Examine full identity, exact row, state, scope and action ownership. No action or extra browser operation belongs in this callback. Verify the approved action, live prerequisites, submission image and available budget in `beforeDispatch(action)`. Deny by throwing or returning false. If a snapshot changes the chooser must identify the same semantic object again. The adapter rechecks page identity, role, label and row before dispatch. A changed or ambiguous binding stops the action. Retain any prior reservation for reconciliation.
- Keep `receipt.ref`, `selection_ref`, `snapshot_ref`, UID, basis, page ID, tool and timestamps under the original step. A thrown error with `error.action` records an attempted dispatch. Only an explicit host response with a reference can establish non-dispatch. An unknown outcome stops the actor and its dependent actions. Never repeat it. Close the actor with `actor.close()` without closing the business page. Preserve the workflow's natural request observations, independent readback, whole-page evidence and actual stop in the single registered report.

### Reserved snapshot steps

Use the same approved `runChromeCase({output,plan_sha256,bound,call,tools,chooseTarget})` for ordinary and interactive steps. Keep `caseIndex` one-based in a batch. For step calls also supply the original step and the same reservation. The official MCP acts. Playwright binds the page and frame and monitors passively. Codex verifies native results against the latest snapshot. Retain required checks on older plans and any explicit business readback. Inspect the approved scope, write budget and available monitors first.

- Fixed steps retain `target.name`. For a current-name choice use `target: {strategy:"snapshot", selector:"#task-area", role:"button", name_prefix:"Review "}`. The selector identifies the approved region or control. Supply the visible precondition in `verify.visible.before_text` where required. Keep original side-effect limits. A row, a guarded chain, a native prompt or navigation recovery retains its dedicated object and authorization checks.
- Only a prefix step calls `await chooseTarget({step,pageId,frame,snapshot,candidates})`. Compare the current approved identity and state with the scoped candidates and the official snapshot. Return `{uid,basis}` for a unique business match or return null. Do not issue browser operations from the callback. Never forward unapproved content. The adapter rechecks the current document, unique accessible name, region, precondition and fresh UID before dispatch. A missing chooser, stale page or ambiguous target stops the step. An ordinary following step uses its own action and observation window.
- Return the exact row, including `locator.choice`, the fresh locator, MCP receipt, readback and both channels. Keep receipt-level times and manual notes outside the row. Missing or changed execution evidence cannot earn automatic monitoring. Preserve the stage-local `.chrome-observation-*.sha256` and `.chrome-projection.sha256` with the originals. These are local consistency checks. They cannot attest to an independently controlled host.
- Publish with the original plan, then compare the action reference, selected identity, precondition, timing, monitoring and independent result with that step in the registered report. A copied status never authorizes another action.

## Business selection under a heading

For an approved native, single-choice dropdown, use the same business plan for either entry. Example step

```json
{"step_id":"choose","action":"select","risk_level":"r0-read-only","intent":"Choose Option 2 under Dropdown","target":{"heading":"Dropdown"},"value":"Option 2","expected_result":"Option 2 with value 2","verify":{"control":{"value":"2"}}}
```

Keep the original risk and a single selection per authorized step. The main Packet retains `select` and its own approved risk, intent and postcondition. Keep the heading and option in the independently approved Chrome plan. The main entry supplies the reservation. For standalone preparation use the approved run once. Optional `max_actions` must equal one. Never execute `stopped_before` or its suffix.

Pass the step unchanged to `runChromeStep`. The [selection adapter](../scripts/native_selection.cjs) uses the full current snapshot locally, matches the exact heading, unique combobox and option within its subtree, and compares the visible native field and menu ownership on the bound document. It retains a scoped excerpt and uses the current UID for a single MCP `fill` with the option text. The generated selector is local readback evidence only. Ambiguity, a hidden or disabled target, an unavailable option, or an unsupported widget stops before selection. Keep candidate evidence and the unexecuted suffix.

Inspect `selection_result` for independently read selected text and value, and `label_result` for the associated label. Add `verify.control.label` only when the label itself is required. A missing optional label is a collection gap. A missing required label fails that check while preserving the measured selection. Stop on unknown dispatch without repeating the action.

## Row actions and unique buttons

Use this target on one approved click when the business object is identified by the visible record from the current attempt. Pass the original step to the same adapter through either entry. Keep the subsequent result check separate.

```json
{"strategy":"row","role":"button","name":"Send","scope":"Approved","source":"Created this round","fields":[{"column":"Reference","optional":true},{"column":"Full name"},{"column":"Status","expected":"Approved"}]}
```

The [button resolver](../scripts/row_target.cjs) reads the one visible source and one region by exact accessible label or heading on the bound main document. Use an approved current record with named fields (`data-field` or adjacent definition terms), or structured strong/output values in the confirmed field order. Keep at least one required identity field plus the expected state. The optional reference may be omitted from comparison only when unavailable throughout the list. A visible conflicting number, ambiguous name and state, missing source, or uncertain button ownership blocks the click. The adapter supports ordinary HTML tables with unambiguous headers. It checks a shared row or explicit fixed-column links, the hit point, and the actual action within the current MCP snapshot. Do not substitute vertical alignment, a guessed index, or a coordinate click.

For an anonymous action that is itself the entire approved target use `{"strategy":"unique","role":"button","name":"Delete"}`. Two visible buttons of that name block even when one is covered. Never downgrade a record-specific action to this strategy.

Retain `target_evidence.attempts` with the source values in field order, row differences, button associations and the reason or selected UID. When the bound list or viewport changes before dispatch, the adapter discards that locator and permits one fresh read-only comparison against the original record. Never retry a possibly dispatched click. Capture the authorized original viewport or retain its absence reason. Keep raw approved field values in the local run only.

## Bind and act

- Use the [actual official tools](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/docs/tool-reference.md) advertised in this host. Confirm page ID using `list_pages`. On that page read only `({url: location.href, timeOrigin: performance.timeOrigin})` via `evaluate_script`. Compare the exact approved URL. Attach Playwright via CDP to the same already-open Chrome browser. For legacy verification, load `observeStep` from the selected suite's `ui-test/scripts/observer/step_observation.cjs` or its `explore/scripts/step_observation.cjs` compatibility export.
- For native checks omit the optional observer argument. For legacy verification call `await bindChromePage(browser, {pageId, url, timeOrigin}, observeStep)` from `scripts/chrome_page.cjs`. It matches the current document among existing same-URL pages and records the CDP target ID. Retain the bound object in a local session that stays open across MCP calls. After the approved action, Playwright may continue on a same-origin document in the same CDP target. Stop on pre-action document changes, navigation outside the approved origin, or loss of target identity.
- Read a current `take_snapshot` with the confirmed page ID, match the exact visible control in its business context, and retain the bounded excerpt identifying its UID and label. For a write or visible check, arm `const step = await bound.begin(planStep.verify)` before the selected MCP business action. For a read step the snapshot is the MCP action, so arm the check before taking it. For a write use a named `fill` for input or native select and `click` for the confirmed button. Preserve the actual call reference if available. Immediately after the MCP call, use `await step.finish()` for the current tab's readback. For a planned write use the adapter to finish the existing read-only observation if the call outcome is unknown. For other actions cancel the observation on an unknown call and stop. Do not retry or issue a direct request to fill evidence gaps.
- Save the original authorized viewport from `take_screenshot` in the reserved run folder. If MCP cannot write the path, use a host-provided local copy of the tool's image if available. Keep the original failure and record the missing reason if no original can be saved. Preserve the readback's separate page and interface assertions.


## Same-document evidence

For an embedded target, use the step adapter with a snapshot target and add `verify.frame`. Use the visible iframe owner's unique selector, title and exact approved URL. A supplied `timeOrigin` must also match. Playwright records the observed document identity and rechecks the same frame before dispatch and after readback. Require exactly one live child with the approved URL, including hidden peers. In the full MCP snapshot require a unique Iframe name matching the title and one nested RootWebArea with the approved URL. Stop if the name and document identify different subtrees or the root is missing or ambiguous. Never substitute a same-name field from another frame or infer the available options of an unopened field.

For navigation, declare the next required control or visible region. For a fresh query, check both the actual filter and result identifying that object. For example, the following synthetic step expects a new result for T-02.

```json
{
  "frame": {"selector":"#frame","title":"Task panel","url":"http://127.0.0.1:8442/panel"},
  "control": {"selector":"#filter","label":"Task ID","value":"T-02"},
  "visible": {"selector":"#result","text":"T-02 ready","require_change":true,"timeoutMs":3000},
  "response": {
    "origin":"http://127.0.0.1:8442","pathname":"/query","method":"POST","timeoutMs":3000,
    "object":{"source":"json","key":"id","value":"T-02"},
    "business":{"key":"accepted","value":true}
  }
}
```

Use `visible.require_change` when the case needs fresh evidence. The baseline records the visible text or the absence of a visible result. An uncertain baseline blocks dispatch. A result identical to the old text cannot prove change. Supply `before_text` to additionally require a specific prior value. A generic toast alone cannot identify a query or write.

The response window starts before the single action. It stays open until its original deadline even after a successful response, to detect duplicate matches. The default is 3000 ms. Use only an attributable signature. Exclude background traffic, other objects, redirected requests, responses to earlier requests and other frames. Record uncertainty when the signature cannot distinguish a background operation. Stop on ambiguous or missing evidence. Never retry to obtain a result. The observer records `timing.started_at` and elapsed milliseconds for the tool return, UI check, matched request and readable response where available. Inspect `document`, `frame`, `page_result.baseline`, `interface_result.matches` and the separate assertion outcomes in the step record.

## Local Chrome step adapter

For a step that supplies an approved `target`, import `runChromeStep` from `scripts/chrome_step.cjs`. Pass the bound Playwright document, the approved step, the actual MCP tool list, the serial local MCP bridge `call(name, args)` and the reserved output directory. Return `{ref,text,error}` from the bridge, with the original PNG in `image` as a Buffer for a screenshot. The reference identifies the actual host call. Keep raw tool output under the current data authorization.

In a batch, pass the case's one-based `caseIndex` to give original screenshots distinct names when cases share step IDs.

- For a snapshot step, use `target: {strategy: "snapshot", selector, role, name}`. The adapter observes the exact visible business control, uses the latest snapshot for the UID and retains the matched UID, role, name and call reference. The adapter requests a selector-scoped snapshot when the version advertises it. With a full-page snapshot API, process the extra snapshot text in the local bridge and keep it out of model input.
- For an unnamed icon or a pure visual target follow [icons and canvas](#icons-and-canvas). Never substitute one action strategy for the other.
- Check the returned row before any later step. Retain separate page and interface assertions, the original failure screenshot or reason, and the actual action reference when available. After independent readback, the adapter checks that document again before and after the screenshot call. If the document changes, it returns the readback and missing-image reason. A write result that remains unknown ends the attempt. Leave the remaining plan suffix unexecuted.

Publish the returned rows using the same reserved plan. Scoped snapshot rows carry the selector and snapshot receipt in `locator`. A viewport row carries original-image and CSS coordinates, the original screenshot receipt, the before-state observation and the `click_at` receipt. The stage report lists independently observed assertion statuses and links to the originals.

## Web feedback

Use the existing Chrome step or ordered case adapter. Pass the original step unchanged to both execution and publication. The adapter observes visible notices in the bound document, including notices outside a form. Default selectors cover common toast, message, notification, alert, status and dialog elements. Their severity is unknown. Select approved, non-sensitive containers only. For custom surfaces supply `feedback` beside `verify` on every applicable original step, including reads. Set `expectation` to `no-error` for an explicit no-error requirement, otherwise `observe`.

```json
{"feedback":{"expectation":"no-error","source":"LOOKUP-02","channels":[{"kind":"toast","selector":".lookup-error","severity":"error"},{"kind":"notification","selector":"[role=status]","severity":"info"}]}}
```

Custom channels replace defaults. Use distinct CSS selectors in priority order with kind `toast`, `message`, `notification` or `modal`. Use `error` or `info` only when the component's business meaning is established. Use `unknown` for mixed notices. Do not infer severity from red pixels or matching text. An independently verified final value on the very same status node is an annotation. Keep earlier unexpected values and other nodes as separate observations. The optional `source` binds a unique business action identifier in the attempt to a matching DOM `data-action-id`. Omit it when unavailable. A later observation can cite a prior verified source on the same document and frame. Never repair an expired assertion or retry a write.

Keep the original completion signal and time limits. Return the adapter's `feedback` receipt unedited. Times in milliseconds are relative to the observed document's time origin. Check its scope, baseline, changes, coverage and image request against the original step and tool receipt. A missing end leaves duration unknown. The observer covers matching DOM transitions, not arbitrary pixels, native prompts or inaccessible documents. A gap in auxiliary monitoring is an annotation. A gap for a required no-error check leaves evidence insufficient. The publisher derives `findings` separately from the business status. Retain their occurrence IDs when returning pending issues. Reissue only from the same original.

## Guarded read-only case

When the task requires checking the same object through a sequence of display reads, include a case-level `read_guard` with an approved unique visible `selector` and exact `text` for that object. Use a selector scoped to the authorized, non-sensitive object identifier. A rejected candidate may be retained in the receipt. Use only snapshot targets, `action: "read"` and `verify.visible` for this contract. The target identifies the control, and the scoped visible selector independently identifies the value. Mark a step `display_only: true` only when its text mismatch cannot invalidate later reads. Other mismatches stop the sequence. Do not add this designation to a receipt or revise the plan after seeing a result.

After checking the reserved bytes and page, call `await runChromeCase({plan,bound,call,tools,output,caseIndex})` from the step adapter once for the approved case. Supply the case's effective target URL and a distinct real call reference per snapshot. The adapter checks the same document and object around each read and honors `stopped_before`. A mismatch is eligible for continuation only with a verified scoped value. Missing targets, loss of binding or unconfirmed prerequisites stop the case. A first failed object check records a candidate without dispatch. An authorization stop before any check leaves no attempt. Store the returned case receipt as is.

On delivery compare the per-attempt `attempt_progress` with whole-case `progress` and `final_passed`. The verified last approved read completes the case, including the read immediately before an explicit stop. A failure anywhere in the approved prefix prevents a pass. A passing prefix still leaves the unauthorized suffix unexecuted and blocks formal handoff. A later successful attempt cannot erase earlier failure. Any such failure still requires review by the main workflow before a formal handoff.

## Icons and canvas

For two dropdowns with the same placeholder, use the approved headings and [native selection](#business-selection-under-a-heading). Inspect the heading, selected UID and option in each snapshot excerpt. A placeholder alone cannot identify the control.

For a top-level, uniquely labelled region, give the verified business name of the icon or point. Use a single approved `click` with `verify.visible` including distinct `before_text` and `text`. Set `capture_viewport: true` only for an approved, safe image. Keep credentials, unapproved screen data and hidden DOM out of model input. Use only a local image review within the approved boundary. No external model is needed.

- An unnamed button with an icon uses `{"strategy":"icon","scope":"Inbox","name":"Refresh"}`. Use the ordinary snapshot route for a named node. Require one hittable button in the current named section and a matching current region and button UID in the full snapshot. Use the nearest enclosing region in the snapshot. Exclude nested regions. If image alt text names the button, stop the unnamed route and recheck the named target. Image confirmation precedes the snapshot. Dispatch one official `click` with the current page ID and UID.
- For a point drawn on a canvas without an actionable node use `{"strategy":"viewport","scope":"Palette","name":"Green check"}` and include `allow_click_at: true` in that exact approved step only. An unspecified or false grant permits no coordinate click. A visible canvas inside a button cannot use this route. No coordinate fallback for a missing UID, failed node action, uncertain ownership or inaccessible control.
- Pass `host: {source,version}` with the actual MCP package/source and observed version, plus its live tools list to the adapter. Keep the local host evidence. Pass `locateViewport({filePath,width,height})` to inspect the authorized original PNG. Return `{scope,name,count}` based on the objects actually identified in the image, plus image pixel `x,y` for a canvas. Do not echo the planned values to simulate identification. Zero or multiple matches, different scope, unavailable original, unverified precondition, failed hit test or any viewport change blocks dispatch. The [visual checks](../scripts/visual_target.cjs) support main-document sections labelled with `aria-label` and role regions. Keep the visible target isolated within the named area.
- Preserve `visual_evidence` including host inventory, viewport and original receipt, `before_readback`, the action receipt and separate same-page readback. The canvas locator records image pixels and actual CSS coordinates calculated by dividing each axis by the device pixel ratio. Never add document scroll offsets. If the current host lacks `click_at`, report the stop and mark the positive case unverified. Playwright only observes. Keep earlier receipts for reading, never run an old unscoped coordinate plan.

## Return the observed result

```text
python scripts/publish.py --suite MAIN --project PROJECT publish RECEIPT.json
```

The receipt contains `run_id`, `plan_sha256` from preparation, ISO timestamps with timezone offsets `started_at` and `ended_at`, `binding` from the verifier and `steps`. Optional `official_guides` lists only guides used with `name`, `version` and `reason`. Each attempted step is an ordered row with `step_id`, `status` (`passed`, `failed`, `blocked`, `unknown`), a `reason` for non-passing statuses, the available `locator`, `action_tool`, `action_receipt_ref` and independent `readback`. Use the adapter's row for a planned target. For earlier UID plans, the locator uses `pageId`, `uid` and `snapshot_excerpt`. Use `image` for an original saved under the reserved run folder, as a run-relative path, with `image_receipt_ref` for a planned target. Record `image_missing_reason` when no original can be retained. Never invent a call, return value or image. If the host fails before any step, use an empty step list and a top-level `reason` naming the missing capability. Supply a top-level `reason` also when stopping before the next authorized step without a failed action.

For a batch receipt, place each case's `binding`, `steps` and optional `reason` alongside its `case_id`, `branch_id` and `attempt_ref` in `cases`, in approved order. An unstarted case has no binding, an empty step list and a nonempty reason. Its approved attempt_ref is a reservation only. Publication records not_executed and zero dispatches. Once target verification starts, keep the bound step, its stop reason and the scoped candidates even if no action was sent. A stop reason and a missing image alone do not document a check. Preserve an explicit empty candidates list for a confirmed absence or missing_capability for the specific unavailable host tool. The adapter records ambiguous snapshot excerpts with candidate_receipt_ref or visible match ordinals within the approved scope. For an explicit host refusal retain the action receipt and dispatch_outcome of not-dispatched. An uncertain action still counts as attempted and must not be repeated. dispatch_count counts business actions, including planned read snapshots (one per planned read on native_version 2, with legacy native zero-count observations preserved), independently of auxiliary observations, requests and successful writes. If actual step material is missing, report the gap without replacing it with an empty reservation. Publish once after the batch to get one report for all cases.

Check that publication returns `report_html`, `stage_record`, `observations` and `step_evidence`. Inspect the stop boundary and same-tab identity in observations. If publication fails after the original is sealed, retry only publication with the same receipt. A subsequent preparation requires a separately confirmed run identity.

## Parent steps, query and confirmation

For an approved search and one entry click, use the same two original steps for either route. Keep the Packet action `click`, the exact intent and postcondition, and `r2-ui-write-test`. Both the main workflow digest and the independently approved plan bind the original steps with their business scope, input source and permitted child operations. Use a separate approval for each independently permitted trial. Never change the approval reference to repeat an action.

The query target contains `strategy: "query"`, `scope` (named form or region), `field` (visible textbox name and source column), `name` (search button), and `result` (the full approved row target described above, with all columns required). Set `max_actions: 1` for one use of each authorized action and `allowed_actions: ["fill","check","click","wait"]`. Use `verify.query` with an exact `text` pattern such as `Current search: {value}` and a `timeoutMs` from 1 to 60000. The actual value comes from the current creation record. Leave out technical locators and literal overrides. A missing or ambiguous control is a positioning stop. Ask for missing business information only when the prior result cannot provide it.

For an entry that leads to an unapproved confirmation, use the exact same row target as the search result. Set `from_step` to the immediately preceding query's ID, `max_actions: 1` and `allowed_actions: ["click","inspect"]`. Set `verify.dialog` to the identity `column`, exact dialog title `text` with one `{value}` and `timeoutMs`. Only the entry click is allowed. The independent dialog readback either verifies the identity and stops with `blocked`, or leaves the effect unknown. Keep the dialog open. No confirmation, cancellation, resend or dependent action is performed.

Use `await runChromeCase({bound,call,tools,output,plan_sha256,caseIndex})` from [the step adapter](../scripts/chrome_step.cjs) with the preparation result. Omit `caseIndex` for a single case. The [action adapter](../scripts/step_actions.cjs) reads the reserved bytes in order. It takes a fresh full snapshot before each dispatch and records the scoped excerpt. Playwright checks values and the changed condition, matching row and confirmation on that document. Use the returned `binding`, `steps` and optional `reason` as the case receipt. Preserve `source`, ordered `subactions`, and any `confirmation` in the original observations. A readback is an observation with no dispatch. Inspect original locator and action references separately.

Claims in the project's run directory survive run and attempt changes. Each is consumed before handing off to MCP, including unknown outcomes. Keep these files during reconciliation. This supports the reserved workflow only. It cannot control another project root or direct use of host tools. Never restart a case to repair publication. Use the captured receipt again.

## Confirm one business write

Use an approved single click with a snapshot, row or unique button. Add this to the approved step as `verify` when the case explicitly accepts a same-object acknowledgement. The observer reads only natural traffic. Do not send a request or trigger a second submission.

```json
{
  "write":{"level":"accepted","allow_receipt_only":true},
  "response":{"origin":"http://127.0.0.1:8442","pathname":"/api/accept","method":"POST",
    "object":{"source":"json","key":"id","value":"T-02"},
    "business":{"key":"accepted","value":true},"timeoutMs":6000}
}
```

Require a nonempty approved object ID, a unique matching request and the same identifier field and value in its response. An absent identifier, a different ID, HTTP status alone and duplicate events do not prove acceptance. Use a boolean `accepted` field whose false value explicitly means refusal in the approved business contract. Set `level` to `rejected` and `business.value` to false for a negative test. Other response formats need their own reviewed contract.

With `allow_receipt_only: false` or a `sent`, `delivered` or `feedback` expectation, include `visible` with a selector, exact text and `require_change: true`. For object state, require the full ID in the expected text and specify the precise state for that level. Add `write.rejected_text` for a distinct object-specific refusal. For feedback, preserve the observed text separately even if generic. A feedback-only observation cannot establish the write. Inspect `readback.write_result` for acceptance, sent, delivered and feedback. Preserve page and response facts together on disagreement.

For a standalone approved write use `runChromeStep` with the reserved output directory, plan_sha256 and the unchanged sole step even when the page assertion is omitted. Never select a step from a batch with this helper. For any sequence or batch use `runChromeCase` in order. Dependent cases require the preceding serial batch handoffs from the same reservation. Both paths consume the same durable allowance for the approved object and action before dispatch. Missing reservations or a changed plan stop the write. Review `dispatch_count` and any `dispatch_outcome`. A blocked step has zero effects. Count a possible dispatch once and let only the existing observation finish. If the tool receipt or business result is uncertain, preserve the screenshot or reason and stop dependent steps without switching executor. For a later read-only feedback step, cite the original write receipt and independently inspect the current page. Never subscribe again to a prior step's response. Retry only publication with the identical sealed original.

## Review a single write after a query

Use `runChromeCase` for the reserved sequence. Keep the original query. If the approved entry directly submits once, use its exact result row as the next target, set `from_step` to the query ID, `allowed_actions: ["click"]`, `max_actions: 1`, and the single-write verification contract above. The receipt object ID must match the current query source. Keep the confirmation branch separate. Do not confirm a dialog without approval. When permitted, preserve the viewport before submission and after verification.

For a following feedback step use `action: "read"`, `risk_level: "r0-read-only"`, the immediately preceding write ID in `from_step`, a named snapshot target identifying the page, and only `verify.visible` on the same feedback selector. Omit action budgets and write observers. The feedback records its own page result. It cites the preceding tool receipt and original conclusion without upgrading it. An unknown write stops the attempt before this dependent step.

From either start module open the unique stage report. Check the attempt and step IDs, original data, excluded candidates, child actions, binding and dispatch count. Use the final index to compare the plan, step evidence and original observations. Keep raw tool calls and response logs outside step prose.

For a nameless table row in a verbose MCP snapshot, require a named region, all approved cells in order and the exact button nested in the action cell. Compare each cell with the independent current row. Reject incomplete, duplicate or stale matches. Preserve the bounded region, row, cells and button excerpt for publication.

A refusal on the actual verified alert or status node is expected only when it matches the rejection plan, the same object was rejected and the required unchanged field proves no write. Retain any additional notice for separate review.

## Technical observations during a step

Use the standard adapter for each dispatch. It listens on the bound tab for console messages and script exceptions. It retains channel, order, relative time and whether the approved object ID occurred. An explicit shared event identifier such as [event:27] can associate an exception with its console copy. Repeated exceptions remain separate. A page-level event does not establish which frame caused an error. Check the scope before attribution.

Use verify.response for object-specific requests. Without it only scoped network failure categories and HTTP error status can be observed. A write records each attributable natural request, response status, transport outcome and approved boolean facts. Do not issue any request for verification. An HTTP status alone proves no business result. Distinguish a request made after action return from a reply to a prior step.

When the approved response contract includes required booleans, add verify.write.required with the names attachments or audience, or both. For an expected rejection requiring an explicit no-write assertion, use the single field unchanged. Retain the original invalid input and verify unchanged is true. Do not infer absence of writes by counting requests. If those fields are unavailable, report the missing proof. Inspect the main acceptance independently. Preserve both sides of a conflict, the page failure and any unresolved write. Stop dependent actions and never retry a possible write.

An unresolved approved write can surface in a later monitored step of the same case. Only the live request object on the same page and frame can bind that response. Keep the original deadline result and the observing step's technical.late_responses with the original step, request index, time offset, HTTP status and any verified acceptance boolean. Events between observation windows, in another document or after the case are outside coverage. Recheck required state through verify.visible.before_text or the approved read or write guard. Stop before acting if the prerequisite no longer holds.

## Native dialogs

Before binding, verify that **every** Playwright connection, including any launching context, observes dialogs passively. An unrelated context with default handling can close them. Use an isolated, exclusively controlled browser. If another client may act, stop before triggering. With chrome-devtools-mcp 1.15.0 start the authorized isolated host with `--experimentalStructuredContent` (disabled by default). Preserve the action receipt reference and forward `structuredContent.dialog` unchanged. The adapter also accepts this field as `dialog` for existing call adapters. If the host lacks structured results or `handle_dialog`, stop before the planned choice. A text-only result, conflicting fields or a missing browser event cannot authorize a choice. Never set an automatic dialog choice on the trigger.

For a known main-document prompt, use the original reserved `runChromeCase` plan with one snapshot button click, `max_actions: 1` and a changing visible assertion. Use the exact object ID in the button name, visible baseline, expected text and dialog message. The browser supplies the message on beforeunload, which requires a real prior activation. Preserve actual prerequisites and verify the destination or the retained page. Require the same ID in any write receipt.

```json
{"native_dialog":{"type":"prompt","object":"T-02","message":"Review T-02","choice":"accept","prompt_text":"LOCAL"}}
```

Use the approved type (alert, confirm, prompt or beforeunload), exact message and explicit choice (observe, accept or dismiss). Include the approved prompt text only for prompt acceptance. The original plan and approval digest govern both the trigger and any choice. A web Modal remains a web feedback event. The [native observer](../scripts/native_dialog.cjs) compares browser events with MCP and uses only the official `handle_dialog` on the selected page. Playwright never accepts or dismisses. A choice consumes one allowance even if its result is lost. Verify the same object independently after closure. For each original step inspect the trigger sequence, receipt, frame, opening, closure, actor, effect, choice count and missing native image explanation. The [receipt checks](../scripts/native_dialog.py) reject mismatched authorization or sequence.

An unexpected dialog, a missing capability or conflicting closure evidence stops the affected sequence. Preserve an open prompt without waiting for page responses, mark any possible write unknown and never trigger again. If an unapproved client acted, report a control failure. A viewport screenshot cannot prove a native prompt was visible. Use event evidence and note missing coverage when no opening was captured.

## Consecutive approved writes

For a fixed unique business object and separately approved snapshot buttons on one main document, pass the reserved output, plan_sha256 and (for a batch) caseIndex to runChromeCase. Use the same adapter for both entries. Never call runChromeStep on an individual guarded write. Each ordered click requires risk_level r2-ui-write-test, max_actions 1, a distinct button name, and the normal verify.write and verify.response checks. Keep the authorized endpoint in stopped_before. The final approved sent state needs its own matching visible result.

Keep ordinary read-only arrival, progress and final verification steps in their original positions. For a display-only read mismatch to allow continuation, provide the case read_guard and mark only that read display_only. The guard checks the visible identity before and after each read. The next write must independently recheck its own prerequisites.

Supply a write_guard on each write step. Each entry gives an approved visible selector and exact text. Keep object, content, audience and any necessary attachments unchanged. Use permission for the current operation's visible permission, and add after to state for the required new state. Each operation needs a distinct records field displaying its independent business record list, initially the specified empty marker, subsequently one exact object ID per record on a separate line. Require a reliable scoped list. A toast or a request count cannot substitute. Include display for a presentation-only assertion, such as the exact expected line breaks in a preview. Keep these approved fields local and redacted. Stop if their meaning, reliability or disclosure scope is unclear.

Example for one transition, in addition to its target and verification

```json
{
  "object": {"selector":"#task","text":"T-02"},
  "content": {"selector":"#body","text":"A\\nB"},
  "audience": {"selector":"#to","text":"Group A"},
  "permission": {"selector":"#allowed","text":"May submit"},
  "state": {"selector":"#state","text":"Draft","after":"Submitted"},
  "records": {"selector":"#submissions","text":"None"},
  "display": {"selector":"#preview","text":"A\\nB"}
}
```

Recheck the reserved approval and original order, live fields and previous records immediately before acting. A reserved action is never automatically released, even after a refusal or loss of contact. Record the original readback, the current effect and its observed details separately. Presentation failures and unplanned messages do not invalidate independently verified business results. A missing or conflicting effect, recipient change, repeated or wrong-object record, missing authorization or rollback stops dependent actions. Preserve the original assertion and unexecuted suffix. Never reconstruct missing evidence by retrying.

The [dispatch checks](../scripts/write_chain.cjs) and [publication checks](../scripts/write_chain.py) apply only to these approved steps. They cannot protect an unrelated client, a changed authorization identity, or a page transition between the final read and the browser command. If concurrent changes make the action unsafe, stop for review.

## Coverage and recovery

For an approved main-document snapshot read with read_guard, declare presentation.readable as true when complete readable text is required. Keep whitespace in verify.visible.text. Only when authorized, include presentation.stored with selector and exact value for a visible text input or textarea, and presentation.selection with selector, label and value for a single native selection. Treat the storage field as evidence of what that view shows, never as independent database proof. Approve display_only only where a display defect alone permits the next guarded read. A source or channel mismatch stops dependent work.

The same-page reader measures non-space character rectangles, ancestor clipping, opacity and hit targets. Inspect the approved original for color, compositing, non-interactive overlays, canvas or other effects these samples cannot establish. Do not claim general visual compliance or turn an unavailable check into success. Missing optional images do not invalidate an independent value.

Feedback covers the declared channels in the bound document during the recorded interval. Record unbound frames, canvas, popups and document interruptions. Rebind before entering another surface. Before preparation, include each case's original_case with the same case_id, its case-wide expected_result and steps in order with step_id and verbatim expected_result. The plan approval SHA covers this snapshot. Match it to the approved source and preserve full-process no-error requirements even when the generated feedback section is absent. Where wording is ambiguous, explicitly set feedback.expectation to no-error for each required step. Do not remove approved requirements or use a different case. A historical plan without this snapshot supplies only its own recorded expectations.

Use the bound adapter even without feedback configuration. Preserve both feedback and technical receipts through the same-page read. Submit supplementary material with evidence_source manual or external at receipt, case or row scope. Conflicting source labels cannot prove standard execution. The publisher records monitoring.kind, source, required, basis and independent feedback and technical status, events and reason. A missing count means unknown. Review incomplete intervals with their known events. An optional gap is a note and cannot invalidate independent business success. A required gap is insufficient, even if the final page looks correct. Keep references out of the current attempt. For read-only historical display, mark only non-executing references with reference_only true. An image request and return inside one observed event give a candidate contemporaneous image. Verify its actual pixels. Later images never replace it. Compare each independent sample timeline after execution, splitting untriggered, outside-window, uncovered and in-window missed events. Record each known miss as failed monitoring, never as detection or invented business evidence.

For a bounded two-step read-only navigation use runChromeCase with the reserved original. Both separately approved snapshot button clicks need risk_level r0-read-only, max_actions 1 and the same changing verify.visible field with require_change true and distinct before_text values. The second button has a distinct name and navigation_recovery containing from_step and object (selector and text). Its before_text must match the specific first failure. Preserve both checks even after success. Stop if the document, original object, authorization or outcome is uncertain. No refresh, changed input or write retry is allowed.

## Linked cases

For a creation case that calls a review in the same approved round, list each Packet once. The adjacent caller and callee share the session guard, earlier dependencies, target URL and approval. Keep the common setup on the caller. Copy this example's shape to both its Packet entry and Chrome case, substituting approved fields and values.

```json
{
  "linked_call": {
    "packet_id": "P-B",
    "resume_step": "A10",
    "object": {"selector": "#task-id", "text": "T-02"},
    "state": {"selector": "#state", "text": "待审核", "after": "已审核"},
    "permission": {"selector": "#permission", "text": "可审核", "after": "可发送"}
  }
}
```

Before the named original step, run the listed Packet in the same tab. Use the consecutive write guards across the actual sequence, including the caller's creation and the child's review. Keep the stable identifier, source, audience and write records available to Playwright. A title alone is insufficient. Re-resolve each button from its own row. A missing identity, state, permission, prior record or valid approval stops dependent work.

Use the selected suite's `runChromeBatch` once. For direct exploration, prepare the approved batch as usual and supply its original `packet` path and approved `packet_sha256`, this package as `child_skill` and the selected explore package as `observation_skill` on the prepared handoff. Return after publishing this one receipt. Keep the original `transfer-N.json` and step evidence. In observations, `timeline` indexes actual steps by sequence, Packet and attempt. Both cases use `linked_call.index` to refer to one entry in `linked_calls`, recording the source, return point, observed fields and spent claims. A missing return does not authorize a retry.

When a delayed response crosses a call, match the live request, action receipt, Packet, attempt, document and request index. Preserve the original deadline and the actual observation window. Pause dependent work on a late denial or uncertain result. Keep an unresolved source visible without assigning it to a same-named step.

### Interrupted linked work

Both the normal suite and direct prepared child use the same ordered batch. A write spends a durable allowance before dispatch. Use the same project, approval reference, stable object value and approved state transition across any entry, step name, principal or attempt. UI-only query and dialog subactions keep their own records. Keep the original plan, packet, project-level effect and button claims, window and all per-step files. Never delete or reset them to retry.

On disconnect abort the batch signal. The executor finishes the current observation and returns a paused prefix. Do not publish it as a finished receipt. After reconnecting to the original browser call `runChromeBatch({...options,resume:true})` with the original handoff and a fresh signal. Restore the same target, window, document and attempt. Recovery reads the original identity, content, recipients, stage, prior records, permission and remaining effects before considering the unstarted suffix. Missing or changed inputs, an unknown dispatch and a rollback block dependent work. Preserve the original finding when only display differs. Keep a stopped page open. Independent cases continue serially in another top-level window.

For a sealed attempt use `inspectChromeBatch(handoff)` from the batch entry. It only reads saved transfers, counts, claims and remaining steps. An unconfirmed allowance is never fresh authority. Use the existing receipt to rebuild the report. A missing or inconsistent checkpoint, changed page or inaccessible original requires review, never automatic resubmission.

### 本地整页与定位视口

在获准取证的同一业务页运行。步骤可用 `business_object` 指明非敏感对象。页面内滚动容器需要露出目标时，仅在确认滚动安全且允许的计划内提供 `reveal` 的唯一选择器。先保留现场，再滚动补图。每次核对原步骤、对象、尝试、时点、字段与整页上下文。操作返回时的画面不能直接当作最终成功。失败或超时保留停点，缺证按原原因单列，未执行不取图，不重复发送。

已确认使用测试数据的 Web POC 保留业务原图、实际值、预期和反馈原文，含网页自带星号。每个时点均核对完整任务、人员、接收人、邻行与屏外内容。发生附加遮挡、裁剪、错时点或对象不可辨时，拒绝当前画面的核验。审核人和发起人同名时，以记录号和可用身份依据区分，没有依据则标明不足。按原时点保存已消失提示的原文与缺图记录。只读补拍限原授权的同对象、同版本、同结果，保留原缺口。

标准入口在已批准的实际页面上提供本地适配器 currentPoc(page) 和 credentialFree(value)。前者独立复查项目、测试来源和环境，返回 {poc, surface: 'business'}。后者在本机检查业务文字、读值和提示，只有与认证材料隔离时才返回 true。先在获准的本地登录路径完成认证。页面来源或认证隔离不明即停，不得外送、记录原始认证信息或重提结果未知的写入。业务整页按需核查，原稿指定必验的现场原图和补拍图须以 reviewPage 核实。受控原图与图文只用于许可内的交付和复核。

主入口把与获准 Packet 一致的 poc 保存到 Chrome 预约中。独立调用 prepare 时按本轮 Chrome 原批准传入同一项目的 poc，不能以 Midscene 许可代替。runChromeCase、runChromeStep 和批次入口按预约核实原图边界。业务原图不应用步骤级或项目遮罩。 只读补拍 revisitStable 也需提供上述适配器。历史材料保留当时可证事实与遮挡。未声明 POC 的旧项目继续遮盖标准敏感字段，其他敏感内容须在计划中设置 `maskSelectors`（Midscene 用例级，Chrome 步骤级）。仅在对应视口另有许可时设置 `capture_viewport: true`。Chrome 的 MCP 原视口保留其独立工具回执，适用安全画面限制。Midscene 的本地辅助视口不证明模型实际接收内容。模型输入仍用获准的原始视口和既有范围，不向模型提供整页。若原视口包含未授权数据，停止对应调用。报告里的整页标识只表示来源和初步完整性，实际内容需看图复核。

### 整页故障与当前用例停点

探索逐步尝试整页取证。已证事实充分时，保留辅助图故障并安全继续，提交前和关联步骤适用同一规则。只有后续操作会破坏唯一必验现场时才为缺图暂停。核图时提供本机 reviewPage。回调接收按本次证据范围采集的原图 original、图像身份 image、日志 metadata 及独立 business.observation 与 business.readback，禁止把业务字段展开到日志参数。现场查看原图，逐项对照同页回读、实际对象、时点及可辨内容。返回核对过的 capture_id、sha256、step_id、object_ref、point、readable 与简短脱敏的画面依据 context。只有布尔结论、尺寸或摘要不足以放行。定位视口单列。任何回调均不得触发业务动作、扩大可见范围或向外发送原图。

若本步出错，repairPage 可在原页暂停期间修复本地采集配置并返回简短脱敏的 repair 依据。执行器在同一文档内重新采集一次，保留原件、原故障、修复时间和新图，复查仍不满足时保留缺口，按必验事实与后续操作判断能否继续。弹窗确认前也要保留原现场，瞬时回执不得以后图替代。写入次数、授权与原读值单独保留，不得通过重复派发补图。已完成独立核验的读值不会因截图故障而撤销。

只有原计划允许只读重访的稳定详情才能给步骤声明 revisit。提供既有许可的 permission_ref，并用 object、version、result 各自唯一的 selector 与确切 text 核对对象、版本及结果。对象值须等于 business_object。仍须同页独立核实这三个可见值。可安全重访时保持截图待补和报告质量缺口，允许继续。仅在下一步将破坏唯一必验现场时暂停本例，依赖项等待，明确独立项在新窗口串行执行。未经证实的未知写入优先按原流程停止，不得重提。

### 离页后只读补拍

只对已获准安全重访的稳定详情声明上述 revisit。对象、版本、结果各用唯一可见的 CSS 选择器。原时点专属或瞬时画面不得声明重访。原用例或步骤的 evidence_required 为 original-page 时，该时点画面是唯一必验证据，应在原页完成画面核对。缺失即证据不足，回读值另存。对短暂提示、回执、原时点画面、未执行步骤、不可核实的版本和未知写入不作替代。

现场已离开且采集问题已修复时，仅执行方从 [chrome_step.cjs](../scripts/chrome_step.cjs) 调用 revisitStable。输入 output 为原运行目录，repair 为修复依据，python 为当前套件解释器，reviewPage 沿用原图核查，另传 grant 与 openReadOnly。宿主必须先查验当前身份和原只读授权仍有效，核准同一详情 URL 不产生业务写入。grant 传 role 为 executor、原始 permission_ref、url、stage、run_id、case_id、branch_id、attempt_ref、step_id 和缺图 request_id。字段不是授权本身。openReadOnly 只可按核对后的地址，以对应执行路线打开一次同许可详情并返回其 Playwright Page。不提供提交、操作重放或主动业务请求。禁止以报告或独立校验方身份操作。重访器只支持原地址的主文档，页面需保持可核对。同页读值、原图和画面核查任一不符即保留缺口。

新图、回执和 revisit-请求号.json 追加到原阶段，保留 observations.json 和首次交付。交回 execution-report 以保存的原件重建，核查新版本、首次缺图、修复、实际补拍时间和适用范围。不把补拍时刻作为原时点。

日常探索报告可直接交付。业务复核和格式复核分别按需请求。通过所选套件的 `execution-report` 用 `review_status(stage)` 查看原阶段的版本、范围和意见。需要新增复核时，用 `request_review(stage, roles)` 仅登记所需类别，业务用 `['business']`，格式用 `['appearance']`，两项都要时传两者。登记不派发代理。未请求项不自动启动，也不计通过或失败。查看和刷新不重复派发。

探索补图、改判或重建后，复用同版同范围的有效意见。只标明实质变化导致的失效范围和原因，按需复查受影响部分。正式报告重建和明确要求双检的交付仍须有两份适用意见，由互不交流判断的独立新上下文分别核查。缺一份就不能称双检通过。复核人只读原件，不操作业务。复核状态不改变业务判定。

交互式共用观察器只在写动作已派发后消费新增提示。用动作标记、实际调用时间和原文档中的取图前后标记核对提示节点。原生弹框和普通确认框不能充当回执。提示被遮挡、消失或未能确认时保留现场及缺口。不得因缺图重复写入。沿用脱敏及整页核图要求。

交互监测另记提示节点自身或祖先是否为对话框，不改变异常通道归类。普通确认框、未归属的通用提示及加载状态保留在观察记录，不能认作即时回执。已有同动作来源优先，无来源时只用专门的成功或错误组件识别提示时段，不从文案认定业务结果。

### Reserved edit navigation

For a verified Chrome creation continuation, the main workflow supplies the live edit-link check. Choose the link in the current complete row. The actor checks the fresh UID, cell texts, same-row link, approved route and stable ID before consuming that click's new state. Never use a guessed destination or a second hash declaration for this click. Keep the ordinary same-document rules for all other navigation. Anonymous layout wrappers alone do not identify a different target. Named areas, dialogs, field labels, cell values, disabled state and uniqueness remain significant. Keep reading instructions in the approved step and compare exact business values from the current snapshot.

### Standard semantic snapshot evidence

For each take_snapshot call keep the original MCP response in the approved
project. Alongside ref and text the host returns source with file (a project
relative JSONL path), line (one-based) and line_sha256 (UTF-8 bytes excluding
the line ending). The referenced object holds ref, name, args including pageId,
started_at and ended_at in UTC Z time, and raw including the snapshot text.
Record actual timestamps inside the call window. Never reconstruct missing
records or search for another file with the same name. Exclude credentials
and use this evidence only within the existing data permission.

The standard runner binds this pointer to the current step, actual selection,
approved plan and call window. One read operation uses its dispatched snapshot.
After a click, fill or selection keep the distinct post-action snapshot.
Missing attribution leaves that fact unverified. Do not repeat an action
to fill an evidence gap.
