# Running an approved multi-stage request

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
