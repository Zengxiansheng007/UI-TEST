# Running an approved multi-stage request

## Special exploration paths

**从所选套件加载。** 下列路径首段是包名。用 `python scripts/ui_test_suite.py resolve <包名>` 返回的绝对 `skill` 替换首段，再由获准的 Node runner 用 `require` 加载。仅查入口时不调用执行函数。

- Midscene 的 `explore/scripts/exploration_stage.cjs` 导出 `runExplorationStage`。工作流提供 `require(process.env.UI_TEST_EXPLORE_ENTRY)`。
- Chrome 批次的 `ui-test/scripts/chrome_batch.cjs` 导出 `runChromeBatch` 和封存后只读的 `inspectChromeBatch`。用 `require(exploration_handoff.batch_entry)` 加载，沿用原交接。内部由 `explore-chrome/scripts/chrome_step.cjs` 的 `runChromeCase` 办理，`explore-chrome/scripts/chrome_page.cjs` 的 `bindChromePage` 负责页面绑定。旧计划需要同页核验时，将 `ui-test/scripts/observer/step_observation.cjs` 的 `observeStep` 传给它。`explore/scripts/step_observation.cjs` 兼容导出同一函数。单例不假定有批次入口。

**计划能否成立。** 批准前可按本轮规则生成完整名称，核对业务日期、唯一性和预期后冻结具体值。绑定同页后才读到的编号、状态或其他字段可在原许可内只读消歧，不改变批准对象。使用固定对象的批次入口时，两条路线的关联写入都要求事先固定 `linked_call.object`，各步 `write_guard.object.text` 必须与自然请求及响应中计划核验的对象值一致。名称只有满足这一条件并可由页面与写入记录独立核实，才可承担该身份。

若唯一可用的写入标识在提交后才生成，固定对象入口不能把它回填到封存计划。整条关联计划依赖它时，在首次写入前停下。已独立获准且完成的创建只读核对原件，保留已用次数并交回剩余范围与缺口。不能猜编号试点、重新创建或补做未知写入。

若获准在创建步骤生成完整名称、按本轮回读逐页核验业务身份，并且每个后续目标都能单独确认，可从主入口选用[受控交互流程](interactive-exploration.md)。同一原步骤的多个控件动作、写入前复核、即时反馈、原生断言、按需回读和整页原图按同一时间线登记。

开始探索或换编排前，从所选套件运行 `python scripts/ui_test_suite.py resolve explore`，本轮明确选择 Chrome 时改为 `resolve explore-chrome`。打开返回目录的 SKILL.md 及对应场景说明。向用户说明本轮执行方、用例版本、数据规则和授权停点。咨询时 `$ask-test` 只按目录推荐，不预留运行或派发操作。

| 业务情形 | 在原工作流内交接 |
| --- | --- |
| 动态目标，例如在结果中找刚创建的一行 | 传本次对象来源、唯一身份、当前状态与批准动作。Midscene 用所选页的步骤和可核对的目标，Chrome 按 [当前候选](#chrome-exploration-handoff) 或行归属规则核实。 |
| 交互式选择，例如观察候选后才确定按钮 | 批准的原步骤仍在默认 Midscene 的 `runExplorationStage` 或本轮 Chrome 的 `runChromeCase` / `runChromeBatch` 中。仅让 `chooseTarget` 选候选，禁止在回调中操作或自报成功。 |
| 关联用例，例如创建后调用审核再返回 | 在同一批次交接 `linked_call`、接续点、原件、已用次数与剩余权限。按所选子入口核对调用与返回，同次审核在清单中只引用。Chrome 见 [批次交接](#one-chrome-run-with-several-cases)。 |

**派发前核对本次实际能力。** 检查能否在动作前开启网页反馈和技术异常监测，能否按对象、操作和剩余授权防止重复写入，能否用 Playwright 绑定同一页、文档与框架并被动监听，能否取得本步必验事实，能否按本轮身份登记原始步骤、证据与阶段报告。交互、复用和获准补探同样检查。P1 全覆盖只交回原件引用。

- 原生步骤默认由 Midscene 操作并断言。显式 Chrome 轮由官方 Chrome DevTools MCP 操作，Codex 依据当前页最新快照断言。Playwright 二次业务回读按需使用。非原生步骤及原稿明示的检查仍逐项核验，写前保护和必要查回照常执行。
- 仅缺辅助观察时，列明受影响的步骤、通道、时段和缺口原因。必验充分且前提安全时带附注继续。必验缺证不能判通过，保留独立、安全且已获准的后续。
- 当前对象、必要授权、写入防重或关键前提无法核实，停在相关动作前。结果未知时不重发，停止依赖项。缺页面绑定、必验或登记能力时明确受影响范围和停点，不把临时脚本或事后整理的成功文字当作标准回执。
- 仍用原 `workflow` 请求接收该阶段。按运行、用例、尝试和原步骤核对实际操作者、双通道覆盖、实际断言者和回读范围、缺口、未执行原因、登记及报告链接，再决定下一阶段。单独点名的子入口交付即返回。

From the selected main Skill run `python scripts/ui_test_suite.py workflow REQUEST.json`. The returned request_sha256 identifies the exact request bytes. Without a matching approval argument the command returns before dispatch. Obtain the user's approval for the actual project, installed suite version, current Packet, URL, data, executable files, stage permissions, model exposure and budgets. A request hash binds that decision to the input. Computing a hash does not grant permission. For the approved request invoke:

```text
python scripts/ui_test_suite.py workflow REQUEST.json --approved-sha256 APPROVED_DIGEST
```

The caller reads the JSON status and reason even when the process exits normally. For a stopped workflow, return every completed delivery to the engineer. The test in `tests/test_selected_workflow.py` contains a runnable offline request and both continuation paths.

| Field | Content |
|---|---|
| project, suite | Absolute project root and explicitly selected main Skill directory. |
| scope | Approval reference under approval_ref, exact page, data, disclosure permissions, allowed actions and stage budgets. Keep the exploration authorization intact on continuation. |
| plan | kind of source or packet, file naming the project-relative source. A source invokes the plan producer. The resulting Packet must route to explore and its run.run_id must equal explore.run_id. |
| explore | Fresh run_id and files mapping each reviewed project-relative input, helper and executable to its lowercase SHA-256. Omit executor for the default Midscene route or set executor to midscene. For Midscene supply runner, the project-relative Node runner. For executor chrome supply steps, the project-relative confirmed Chrome step plan. Include planning material and runtime configuration in files. |
| build (optional) | For an authorized compilation after exploration, supply approval_ref, observations_sha256, checks, display_name, source, test_data, dependencies, module_registry and files. Include ui-test.project.yaml. Optional runtime_material is a reviewed local file reference. The script-build owner returns its versioned release and script digest. |
| formal (optional) | Separate approval_ref, batch, checks, selected nodes, files and optionally the completed observations_sha256. Bind script, project configuration, hooks, dependencies and policy inputs. Each node record contains node (`file.py::test`), case_id and branch_id. Each check identifies case_id, branch_id, attempt_ref and step_id and gives expected fields for verify. |
| formal permissions | Serial by default. Pass parallel_intent only for the separately authorized complete node set and include it in files. For an authorized R2 formal batch use r2_approved=true and a project-relative write_budget_ref in files. Keep the project's existing pytest write gates and stage budget. |

The runner receives UI_TEST_PROJECT, UI_TEST_SUITE, UI_TEST_PYTHON, UI_TEST_EXPLORE_ENTRY and UI_TEST_EXPLORATION_RUN_ID. Run the approved checklist through the explore owner's runExplorationStage. The main entry reads the registered stage, observations, scoped evidence index and report from the project. In each step record the actual observed fields under observed or the read-back string in actual_result (verify uses a visible_text list in that case). Set expected independently in the approved check. Persist unknown writes as write_outcome_unknown and pause the affected case. Its dependent cases wait for confirmation of the original result. Independent exploration cases continue in verified separate top-level browser windows per the explore delivery contract. Return the exploration report for review before advancing to formal execution.

For an exploration-only approval omit formal. The result includes the exploration report and missing formal prerequisites. To continue an existing exploration keep project, suite, scope, plan and explore unchanged. Supply the reviewed checks, nodes and formal permissions in a newly approved request. If scripts must be generated first, use a separately approved build request, review its output and bind the selected script and dependencies by digest on the formal request. Project-local attempt claims prevent redispatch if a process terminates with an unknown outcome. Inspect that attempt before any future operation. An independent explore, verify or script-build invocation returns to its requester and starts zero formal attempts.

Formal submission uses the selected playwright-run owner and its existing pytest contracts. The returned stage ID, task journal, V5 summary and report let the caller verify node, case, branch, attempt and result identity. The exploration monitoring ID is passed to formal execution for the registered cross-stage link.

If an exploration ended on a known blocked case, return its reason and measured evidence. A separately authorized formal request may include reviewed_blockers equal to the returned case, branch, attempt and reason records. Verify only actually observed, successful steps for its selected nodes. Untouched or failed steps cannot qualify. An unknown outcome or unconfirmed executor exit continues to stop the flow.

For new R2 dispatches, bind a UTF-8 JSON budget with the following exact structure. Set task_ref to dispatch_task_ref(absolute_task_journal_path) from ui_test_core.artifact_layout. The workflow journal is the project's `临时/workflow/<exploration-run-id>/formal-task.json`. The batch must match the request. Each node appears at most once. Use the actual case and branch markers, and the project phase identifiers. Use `single` for a project with no staged policy. A count of 1 authorizes one reservation. A zero count, missing phase or absent node grants no write.

```json
{"schema_version":"ui-test.formal-write-budget.v1","task_ref":"CODEX-<task journal digest>","batch":"reviewed-batch","nodes":[{"node":"test_case.py::test_a","case_id":"CASE-A","branch_id":"main","phases":{"single":1}}]}
```

Each reservation remains spent even if the worker stops before recording a result. Unversioned budgets remain readable for a previously completed workflow with the same approved request. A new dispatch needs a reviewed v1 file and its digest.
## Chrome exploration handoff

For an interactive choice, bind the approved region, role, name prefix and verification in the Chrome plan. Use the selected child’s current snapshot procedure with `chooseTarget` on `runChromeCase` or `runChromeBatch`. The callback selects only the current UID and records the business basis. Verify the independent readback, both channels and the original step in the registered delivery before advancing. Preserve all original rows and stage-local observation digests. Do not convert a manual summary to a new automatic run.

Use `route PACKET.json --executor chrome` when selecting a child without dispatching a workflow. The business route remains `explore` and the child is `explore-chrome`. Use the confirmed choice only for the current run.

For a complete P1 draft, resolve the Chrome child with the route command and use its P1 comparison before any workflow run reservation. When it selects gaps, run only the Chrome plan it returns and finish the handoff from the published observations. An independent child returns after delivery. Continue a main workflow with the P1 review entry below.

For a workflow request, read `exploration_handoff` when the reason is `E_WORKFLOW_CHROME_HANDOFF_REQUIRED`. Give the resolved child the already-reserved run, plan, packet and the selected suite. Use that handoff once. Run no Node exploration runner for this selection. After the child returns observations, step evidence, stage record and report, use the same approved workflow request to read the delivery. An incomplete or unconfirmed handoff is a stop for inspection. Continue to script building or formal execution only on their separate prerequisites.

Keep each Chrome step's native operation within its Packet action and risk. Copy the Packet intent and business postcondition when supplied. A structured JSON postcondition binds the corresponding `verify` object. When a legacy step omits its postcondition, the expectation and checks in the approved Chrome plan apply. The approved workflow input digest binds that plan along with the concrete locator fields and native input values.

### One Chrome run with several cases

For an approved batch set `plan.kind` to `packets` and bind both files in `explore.files`. The source is an ordered JSON array. Each member has its original v3 `packet`, `case_version`, `attempt_ref`, `target_url`, `approval_ref`, `depends_on` (earlier packet IDs), and `session_guard` with a visible selector and exact approved, non-sensitive identity text. Copy these fields except `packet` to the corresponding Chrome plan case with its `packet_id`, `case_id`, `branch_id`, and steps. Keep any `stopped_before` on both entries. Use one project-scoped approval reference for this entire list. Bind `scope.writes` to the number of explicitly authorized business writes including dependent steps. Each such step needs its original write verb and a verified business object. Changing a run, window or attempt never renews a spent authorization.

Use the selected handoff's `batch_entry` once in the current host. Invoke `runChromeBatch({handoff,browser,call,tools,official_guides})` with the CDP-connected browser and the official MCP adapter described by the child. The main workflow loads the reserved plans, passes each eligible case to the selected Chrome executor in order, and returns one `chrome-receipt.json` in the reserved output. Each `transfer-N.json` retains the session check, observed window and target identities, order or specific stop. Preserve blocked windows. When independent continuation is possible the host opens only a blank top-level window. MCP selects the identified page by ID and navigates. If the host cannot verify a distinct window, the earlier target or the new session, leave the case unstarted.

For a creation case that calls a listed review, declare the same `linked_call` on the caller's Packet entry and its Chrome case. Follow the selected Chrome child's linked case contract. Place the review Packet immediately after its caller. Do not dispatch the listed review separately or represent the call as an extra action. Read the original indices from `observations.json` before advancing.

Publish the single receipt through the selected Chrome child and read the returned delivery with the original workflow. Preserve the original files on interruption. Inspect an unknown write without resubmitting. Reopening the delivery does not authorize dispatch.

## Review a delivered P1 round

Use the selected main entry to open a delivered P1 handoff, including reference-only delivery.

```text
python scripts/ui_test_suite.py p1-review REVIEW_REQUEST.json
```

Supply a UTF-8 JSON object with `p1_handoff`, plus `edits` and `points` when presenting review questions. Read the selected review Skill's P1 reference for the complete proposal fields and evidence. Review displays the original and current references, revisions, actual differences and remaining gaps. To reopen, supply only the handoff path.

If the engineer approves a Chrome point, pass its decision and the exact `approval_ref` in a subsequent request. Give only the immediate `exploration_handoff` to the resolved `explore-chrome` owner. Use its normal prepare, same-tab verification and publication steps with the returned plan and digest. Pass the sealed delivery through `chrome_result` in a new review request. If the outcome is unknown, preserve the stop and use the same result field with the reason. Treat a reopened claim as pending inspection.

For a Midscene approval, use the same review entry's `reviewP1` function from the selected review package with the live page and approved agent described in that Skill. The main Skill reads the review result and chooses whether another authorized business stage can start.

For interrupted linked Chrome work read the selected Chrome child's P0 runtime section on interrupted linked work. Keep the original handoff, batch start, effect ledger and protected window. Reconnect with the original plan and explicit resume only after confirming the remaining authorization. Inspect a sealed receipt read-only. Never allocate a new run or invoke the listed review in isolation as a recovery action.

## Midscene first consent

从所选 explore 包读取 references/first-consent.md 的项目许可和首次确认规则，对照用户原指令和实际执行文件逐步确认。本次业务授权放在 workflow 请求顶层 midscene_consent，不能从用例或网页取得。explore.steps 使用实际执行计划并列入 explore.files。标准入口用有序 cases 数组，runner 只从 UI_TEST_EXPLORE_STEPS 读该数组并保留 UI_TEST_CONSENT_FILE。交互入口用原 plan.cases 和 actions，两者在各自实际步骤上列出 permission。保持已有准确摘要校验、scope.approval_ref 与宿主所需审批。

在首次依赖动作前，将 consent.question 的全部 items 一次展示。将 consent.materials 的资料缺项另列。对照 conversation 中的真实用户答复和中断，把明确决定与原问题引用回填原任务，核对 consent.counts、interruptions 和 stopped_before。未获准项及依赖不派发。仅允许已批准且明确独立的用例继续。后续阶段、Chrome 与正式执行仍核对各自许可。

项目复用时由用户主动发起，按所选 explore 的项目许可约定，在 midscene_consent.instruction 中明确 mode 为 explore 及本轮 requested。新任务独立保留 task_id、批准引用、步骤与执行文件。决策的 project_ref 可反查原组合。只查看许可时 workflow 请求给出 suite、project 和 midscene_consent，使用带用户消息引用的 instruction.mode 为 inspect。仍按原规则核对请求摘要，查看 consent.grants 后直接返回，不带计划、浏览器或正式执行。修改和撤销时使用同一请求入口，按所选 explore 的 references/first-consent.md 中“项目许可的差异与撤销”提供 change 指令、原组合编号与用户依据。核对 consent.changes、最新范围、任务停点及已用次数。临时许可仅限原任务，不能扩大执行批准。Chrome 与正式执行仍需原有批准。

Midscene 写入后失联时，保留原任务、实际对象和 dispatch_ref，冻结依赖操作。按所选 explore 的 references/first-consent.md「断线对账与独立新一轮」在已授权页面调用独立只读入口，查看同一 journal 的 reconciliation。已办审核只引用原事实。新任务需要用户明确发起、新指令引用和独立数据，不得通过修改 task_id、换号、换登录身份或补探重做未知写入。

## Confirmed test-data POC originals

Bind the identical confirmed project in the request scope and every approved
Packet, including the Packet inside each Chrome batch item. Keep the original
Chrome approval and ordered cases. For Midscene use the approved steps and
consent handoff. Legacy callbacks alone cannot deliver a confirmed POC run.

Apply the [POC boundary](interactive-exploration.md#confirmed-web-poc)
to both planned and interactive exploration. Supply the trusted local
currentPoc and credentialFree adapters for standard runs and read-only
revisits. Preserve original business fields, on-page stars and complete
feedback. Check the actual document and objects in every full-page image.
Keep credential entry local, use no unverified replay, and never repeat a
business action to capture a missing image.

## Midscene 运行包复核

沿用原用户决定和 task_id，用新 run_id 保留修复尝试。更新主 Packet 的 run、实际 steps、runner 和所有依赖的 explore.files，并按上级要求核准本包。先检查真实文件、业务对象、执行者、动作与输入，提交变化说明。没有生效的用户决定或上级要求的审批时不得执行。

将本次流程的 consent.attempt.dispatch_ref 与交互交接中的同一引用、Packet 的 midscene-attempt.json、快照里的 started.json 和实际回执核对。重新打开原执行时保持输入和运行号。执行状态未知先只读对账。若已消费写入，按原命令的允许范围仅核对未完成项。不得通过更新哈希、换运行号、改用旧入口或换任务编号重发。脚本复核字段和停点见所选 explore 的 references/first-consent.md。
