# Interactive exploration with linked steps

Use this path for a single test-environment case or one caller with one linked case. It supports a business key generated once during an authorized step, followed by independently verified page transitions. The scope must authorize the key rule and the later operations. If a required identifier, destination, object or effect is uncertain, stop the dependent actions. Keep the original attempt for reconciliation.

## Before any page action

1. Resolve the selected suite and the round's exploration child. Check the real actor, page ownership, guards, observations, full-page review, controlled inputs, raw model visibility where applicable and the report entry. Consult [the traffic boundary](browser-traffic.md). Keep the ordinary read-only reference path for zero-action reviews.
2. Use the [workflow request](selected-workflow.md). Keep the original packets in the approved `plan.file` array with `kind: packets`. Set `explore.mode` to `interactive`, specify `executor` for this round, and bind the step plan, actual Node runner, packets and all project adapters by SHA-256 in `explore.files`. Keep credential values out of every file. Use a unique approval reference per authorized attempt.
3. Bind `scope.environment` to `test`, `target_ref` to the approved project entry, `case_version`, `disclosure`, the ordered `writes` identifiers and any explicit model request ceiling in `model_calls` (zero for Chrome, omit for unlimited Midscene). Only an explicitly authorized first-step `credential_entry` can use the controlled Chrome login in either route. Use two local credential references and a login click. Report that step's actual actor. Do not expose login images or credentials to a model.

## Steps and ownership

The step plan contains `run_id`, `executor`, `approval_ref`, `cases` and the complete `order` of unique original step IDs. Each case carries its packet, case, branch, version and attempt references. Each step preserves its original `step_id`, `intent` and `expected_result`. Give each subaction a unique `id`, its own intent and `kind` (click, hover, fill, press_key or type_text). Fills use `value_ref`. For an actual line break, fill the first line, send `press_key` with `key: Enter` and `focused: true`, then append the second line via `type_text` with its own non-credential value reference. Require an independent focus, caret and partial-value check before either continuation. The focused Midscene key press must refer to the preceding input's locator evidence. Mark a business click with its `write` identifier. Pair dialog opening, confirmation and result with the original step. Only explicitly optional non-writing actions may be skipped, with an observed reason. Use an empty action list for a read. Bind the ordered check IDs in `checks` and, for writes, `before_checks`. Identify only necessary continuation facts in `required_for_next`. The selected monitor also derives mandatory no-error windows from original expectations.

For a linked case include `linked_call` with `caller`, `callee`, `source_step` and `resume_step`. The caller steps on either side of the call are adjacent in its packet. Insert all callee steps between them in the shared order. Carry the same independently verified business identity into the call and return. A new status alone cannot establish object identity.

## Run and return

Use the approved `workflow` command to reserve the stage. Only `E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED` supplies an actionable `exploration_handoff`. Pass that unchanged to the frozen runner.

~~~js
const {runInteractive}=require(handoff.entry);
await runInteractive({...selectedHost,handoff,approvedSha256,runner:__filename});
~~~

The host binds one live Playwright Page. Chrome uses its matching numeric pageId, official MCP tools and call receipts, and a Codex choice from the latest snapshot. Persist sanitized references for each selected snapshot and actual tool call, including run, page, tool, outcome and start/end timestamps. Midscene uses the actual selected SDK in an isolated process with a verified `midsceneRoot`, approved model scope and `verifyHit` before writing. The two children own all business actions.

The project adapter supplies `validatePage`, `guard`, `read` (same-page Playwright locators with labels, expected values and private flags), `reviewPage` for direct visual inspection, approved masks and local `resolveInput`. Provide the verified `subject`, passive `matchTraffic` and `writeProof` for writes. The proof must cite the observed outcome. Do not infer success from the tool, a list refresh or a status code. Preparation and verification callbacks must never submit or replay an action. Check the original again immediately before any write. The journal reserves each intent once. An ambiguous effect stops the dependent steps.

Invoke the same approved workflow after the runner returns. It rechecks the journal, observations, pictures, actor evidence and linked order before the shared publisher registers one report. Reopening checks the same evidence. A reservation without a confirmed terminal receipt has no replay allowance. Preserve that stop and its evidence. A pending anomaly may leave the business path fully executed while still requiring review. Use the delivered link for the [two independent checks](selected-workflow.md) and preserve the distinction between investigated issues, coverage gaps and unexecuted steps.

## Reconciling an interactive receipt

Use one nonempty authorized version across both cases. The ordered after-check IDs are mandatory on every step. A write also needs its ordered preconditions. Every continuation check must be one of that step’s after-checks. A positive proof may name a verified after-check in `transition`. Without that independent transition, require one matching completed natural request and the planned necessary checks, or all checks if none were distinguished. A separate failed display check remains failed even when the write took effect. Never infer delivery from acceptance.

Only for an explicitly approved negative test, set `expected_rejection` on the write step to an object whose `rejected` and `unchanged` values name two distinct after-checks. Require both, a matching refusal and no contradictory request. Only an alert carrying this action ID and the exact non-private refusal readback can be treated as the expected message. Keep unrelated observations separate. An unexpected write stops the negative branch.

Use error components for error severity. Ordinary confirmation dialogs have no error severity. Mixed messages remain pending for review. Link each finding to its original frame and event before publishing. Keep the same passive listener for this run. A late response retains the original request identity and the actual arrival window. An unresolved write cannot authorize another action. If a verified transition permits a read while transport is pending, stop dependent actions on a denial or an unconfirmed response. Never amend the earlier assertion or send again.

### Observation boundaries

For each document, keep a finite, increasing start and end and ordered in-window marks for observation and each actual action. A read-only step needs no click. Preserve missing intervals and interrupted frames as gaps, even when another frame is complete. A required gap prevents a clean verdict. Keep the evidence and continue only while the remaining preconditions hold.

A native dialog blocks the page. Keep its type and time for review and do not answer it. Only annotate a known success component after the action, complete independent same-page checks, confirmed effect on the same object for a write, and no conflicting findings. Message text alone cannot establish success.

A request stays bound to its original step and one-based index until transport ends. Record `response_at` on receipt of headers and `ended_at` on completion, failure or cancellation. A later window may have only the terminal event. Keep previous snapshots immutable and do not invent a response for a cancelled request. Earlier same-window statuses may lack an arrival timestamp. Read historical reports in place. Never infer a missing terminal time from a legacy response time when validating new evidence.

Compare each Playwright check with host UTC timestamps from the action receipts. A write baseline belongs between the previous action's end and that write's claim. Preserve a failed baseline if the step stopped just before the planned write. Every result check must be at or after the last dispatched action ends, including any navigation after a write. An observation-only step uses its own observation interval. Reject conflicting times even if the page shows a success message.

Claim a write inside the observation window before dispatch. A matching request may arrive while the executor is still preparing. For Chrome, read the original write tool's `started_at` from the referenced MCP receipt. For Midscene, use `execution.start_ms` of the verified SDK action after Locate. The outer wrapper, snapshot and planning timestamps cannot establish dispatch. Preserve any matching request that started earlier than that invocation and stop with an unknown result. It cannot establish acceptance or refusal. Close the window before recording the write result, so all action receipts, checks and in-window traffic precede that result. Equal host timestamps are valid at millisecond resolution. Keep historical originals unchanged. Never infer an absent invocation time during read-only verification.

If the original Chrome tool receipt explicitly confirms non-dispatch, retain that receipt and the stop even when one or more requests match during the snapshot refresh or a response arrives later. Keep the full matching traffic in both records. Reconcile the claim, the tool receipt and the window before publishing. Mark the matches as unattributed. They cannot establish acceptance or refusal, release the reservation or start a dependent case. Missing dispatch evidence cannot establish non-dispatch from traffic.

For both executors, keep the feedback window open around the write. On tool return, consume the existing same-document stream for up to four seconds. A candidate must be new after the write mark and actual invocation, visibly present, nonempty and distinct from a confirmation dialog. Keep the original event address and bracket the full-page shot before on-site review. Check the original for readability and relevance under the approved evidence policy. A notification during capture never proves success. Preserve a separate final result or stop image and independent checks. Keep a reviewed current page when no prompt can be established and report the receipt gap without another write. A lost transient moment cannot be restored later.

Check the notice and its ancestors for dialog membership independently of channel precedence. Keep dialog and unbound status, message or toast events for anomaly review. For the receipt image, prefer an explicit match to this action among visible candidates. Without attribution only a dedicated success or error component outside dialogs can identify a candidate. Report a gap when no candidate can be verified. Preserve the original event reference and redacted origin (action, other, unbound). For a write followed by navigation, a single success component may be annotated only when tied to the reviewed receipt image between this write and the next action, with one attributed, explicitly accepted completed response, independent same-object checks after the last action, full monitoring and no conflict. Older sealed results retain their original disposition.

For an unbound toast or message outside a dialog during that window, immediately take one additional full-page image (`notice`), tied to the write and to the visible event where available. Inspect the saved image after the primary receipt capture. The supplemental picture cannot establish acceptance, replace the primary receipt or stand in for the stable final result. When the notice disappears, keep the timing gap. Never repeat a write to recover a picture.

## Confirmed Web POC

For an approved test-data POC, use the selected plan producer and the same
`scope.poc` in each Packet and the approved interactive request. Match the
confirmed project group, product, system and test environment, with
`source` set to `confirmed-test-data`. `business_values: poc-original` and
`credential_isolation: true` preserve business display names, original stars
and task text without asserting redaction. Never migrate old evidence by
changing its flags. The project confirmation supplies no execution permission.

Use the [local boundary checks](../scripts/poc_boundary.cjs) with a frozen
project adapter. `currentPoc(page)` must re-read the approved project, data
source and environment from trusted runtime bindings and the actual tab.
Return `{poc, surface}` with the verified identity and either `business` or
`credentials`. Report an unknown surface if any frame, recovery prompt,
non-text content or transient state cannot be isolated. Never derive permission
from a page label or simply echo the request. `credentialFree(value)` is a
local-only check against known authentication material. Return true only when
the given in-memory payload is clear. Never send secrets into page scripts.
Do not enable browser tracing, raw transport logs or unapproved replay.

For the approved login, supply `resolveCredential(ref)`, `credentialCall`
and `chooseCredential` on the controlled local path only. Use the bound
Chrome tools and the ordinary receipt metadata without saving inputs, raw
snapshots or login text. Never delegate login or recovery to a model. Require
a visible post-login business read before collecting a result image. Use
business-only checks and labels. The approved POC ignores legacy business masks
and private read flags. If the binding or isolation is lost, keep the stopped
attempt and the missing-evidence reason. Reconfirm the boundary before any
new attempt. Do not retry an unknown write.

## Midscene model destination

已确认 POC 的 Midscene 交互入口必须同时提供本次指令和逐步许可。无动作的独立断言在进入、回读及取图前复查当前许可。已派发动作仍需按本对象核对原结果，不可重发。

在交互宿主的 modelService 中按所选 explore 包 references/first-consent.md 提供显式主备组合与内存凭据解析。同一项目同一 task_id 从原 consent.journal 延续请求上限，合并 scope.model_calls 和 consent.instruction.model_calls 取较严值。仅新任务未指定上限时不限制总次数。费用保证、重试可见性和停点处理沿用该文件的“模型请求硬上限”一节。progress 的 modelActions 是业务动作计数。以本轮 consent.journal 按 request_id 统计主、备及重试的实际尝试，分别核对结果与用量。未核实的角色、组合和页面先停。只就差异补问，不能重复原写入。

## Midscene 关联任务的实际写入核对

对按本次许可执行的写入，在冻结步骤上用 effect_guard.state 指定可写状态。把业务位置和意图绑定到主 Packet，仅对最终产生写入的动作设置 write。审批页打开弹窗和随后确认共用一个步骤，确认写 approve。不把清单再次出现、补图或关联返回作为另一次操作。先按实际状态排除已处理、未知及重复目标，列表候选不可唯一识别时保存页面，禁止逐个点选。

在冻结宿主实现 effectFields({step_id, action, phase, scope, subject})。它只提供获准业务字段的 Playwright 定位器及核实过的期望，禁止填入凭据或预先判断通过。宿主先从许可对应的受控项目材料取得预期，不能根据页面现值反推。用 validatePage 核实当前项目、环境和页面，用 guard 及 verifyHit 确认动作控件归属。运行入口会在每个相关动作及 SDK 实际命中前重新读值。

- before 提供 account、object、state 及适用的 recipients。每项为 {locator, kind, expected, source}，以 text 或 value 精确对比，state 也可核实 enabled、selected、checked、editable 的 true。source 只放受控业务来源说明，账号、对象和接收人另用 ref 对应许可引用。object.expected 等于本轮 subject() 的完整业务名称。选择器保留所有候选，不能用 first 或序号挑中一条。多行同名时先用已知身份信息只读限定。一般项目按原有规则设置 private，获准 POC 保留业务值。
- 关联步骤按 submit（或 create、publish）、approve、send 逐项确认。三者都声明同一接收范围。送审后在 after 提供 object 和 identity，两者结合应能唯一标识本次对象。后续 before 复读 identity。可用同一申请时间配合完整名称及当前状态，不能要求不同模块内部编号相等。后续每次写前优先直接核实 recipients。若后页不显示接收人，须在同页核对能随接收范围变动的 recipient_version（与其他字段相同的定位器结构，ref 为 scope.recipients）。送审前与接收人共同核实该版本，或在首次受理的 after 同时回读该版本与实际接收人。只接受能证明该组内容未变的业务修订号。申请时间、任务名称及组名不能替代。无此依据则停。可见接收人变化、条目不唯一或现场不可核查均停止。查看本步原件 effect_checks 的字段、候选数、来源和 remaining 复核。宿主须按写入标识对照实际自然响应，不因弹窗关闭而认定审核成功。
- 对单独自动保存的写入用 autosave 为 true，按获准 edit 效果声明一项 fill、失焦 press_key（Tab）或点击操作。before_checks 和写入保护要放在该动作前。只准创建不覆盖删除。不能核实自动保存时机则停止。主动请求、重放、重复提交及凭技术回执推断送达均不允许。

### 首次受理的名称与编号同格

首次关联送审受理后，若同一格显示完整名称、斜线和十进制编号，先按当前任务、列表状态和申请时间核实唯一行。从该行的业务编号核对中取得编号字符串，保留前导零。以这一格作为 object 的真实 Playwright 定位器，kind 为 text，expected 仍是原始名称。另传 `name_id: {delimiter: '/', identifier: '017'}`。宿主和核验器均不得把多个位置的读值拼成页面原文。核验器用 raw-text 严格核对整格，保留实际值及本次预期。多行、同名无法消歧、编号异常、名称含斜线或缺少独立申请标识时停止。不可将该编号当作接收范围版本或人员身份。
