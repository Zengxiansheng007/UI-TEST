# Compare and deliver a Chrome P1 round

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
