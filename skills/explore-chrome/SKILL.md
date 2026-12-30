---
name: explore-chrome
description: Explore confirmed Web UI P0 steps and P1 evidence gaps with official Chrome DevTools MCP and current-page Codex assertions. Use for an explicit Chrome round from ui-test or an independently authorized Chrome P0 or P1 call. 明确选用 Chrome 时探索动态目标、交互式选择和关联用例，独立交付后返回。
---

# Chrome Web exploration

本轮遇到[动态目标、交互式选择或关联用例](references/p0-runtime.md#special-exploration-paths)，先按该说明核对适用能力和停点。

For P1, first follow the [P1 comparison and delivery](references/p1-runtime.md) using the complete draft and an original Midscene or Chrome attempt. Deliver a fully covered draft immediately. For remaining gaps, use the subset selected by the local P1 script with the Chrome execution steps below, then return the review handoff. An independent call returns after this delivery.

1. Confirm the current Packet, step order, target, synthetic or approved data, observable results and authorization stop. For an independent call, reserve a fresh approved run. For a main workflow handoff, use its reserved run. Read the [runtime and receipt contract](references/p0-runtime.md) for tool binding, plan and publication.
2. For ordinary steps read [native snapshot checks](references/p0-runtime.md#native-snapshot-checks) and use the [semantic executor](scripts/semantic.cjs) via the reserved plan or interactive entry. Resolve by region, actual field, menu, complete row or dialog. Preserve each actual observation and its comparison to the original requirement. A fixed selector and a second Playwright assertion are optional.
   Check that the current host exposes the official MCP tools required by the current step. Use the [official guide registry](references/official-guides.md) to select only the applicable guides and record their use. Check the selected page and pin the original document for identity and monitoring. Stop and return the affected step and unexecuted suffix if a required capability or page identity is unavailable.
3. For an approved workflow with multiple actions per step, read [monitored interactive actions](references/p0-runtime.md#monitored-interactive-actions) before using the [interactive adapter](scripts/interactive.cjs). For an interactive target in a reserved case, follow [current snapshot choices](references/p0-runtime.md#current-snapshot-choices) through the same reserved adapter. Do not perform an extra action in the chooser. Keep the original row intact for publication.
   For a row action or an anonymous unique button, read the [button ownership checks](references/p0-runtime.md#row-actions-and-unique-buttons). Compare the current source, complete identity and state before trusting a button. Take a current snapshot of the selected tab and resolve the confirmed visible business target. For a native selection, match the approved heading, the visible dropdown and its own option. Stop on ambiguity and record any label gap separately from the selected text and value. Use the fresh UID and explicit page ID in the official MCP action. Keep Playwright business readback diagnostic for native steps. Retain mandatory checks on older approved plans. For an embedded target, bind the approved frame before matching its UID. Verify the required next control, the current query and any required change from the baseline before advancing. Report only the field actually opened. An unverified field cannot establish that an option is absent elsewhere.
   For a visual target, follow the [icon and canvas checks](references/p0-runtime.md#icons-and-canvas). Use a current UID for a button. Only an explicitly authorized, independently verifiable canvas point can use an advertised `click_at`. An ambiguous object stops the step.
   For a guarded read-only case, use the [ordered case adapter](scripts/chrome_step.cjs) described in the runtime contract. Retain display mismatches while the same object and all prerequisites remain confirmed. Stop before any unapproved step.
4. For a reviewed lookup and entry click, use `runChromeCase` with the [original steps and approved subactions](references/p0-runtime.md#parent-steps-query-and-confirmation). Read the source from the current document. Recheck the object and stop at any unapproved confirmation. Do not reset the action budget by splitting a step or repeating a run.
5. Preserve each [web feedback window](references/p0-runtime.md#web-feedback) through same-page verification. Bind the original case and its exact no-error scope before approval. Keep both channels active by default. Distinguish ordinary missing coverage from a missing mandatory check. Return unexpected feedback for review with its original business result, even after the page clears. Record who found the target, who acted, who verified, the actual result and the source evidence. Capture the original viewport for UI changes or a failure when authorized. Record a concrete reason when a capture is unavailable. An action with uncertain effect ends the attempt without retry.
6. Publish through the shared stage delivery and return the observations, step evidence, stage record, offline report and any stop reason. End the independent call here. The main Skill decides whether to advance.

For a submission, use the [write verification contract](references/p0-runtime.md#confirm-one-business-write). Require explicit case approval before using a receipt alone. Keep acceptance, final state, visible feedback and dispatch count separate. For uncertain outcomes, stop at the original page for read-only reconciliation.

## Validation

Use the linked runtime contract for [P1 comparison](scripts/p1_exploration.cjs) or [stage publication](scripts/publish.py). Confirm the delivery resolves to the selected case and attempt, including the stop when present.

## Safety

For a browser prompt, first read the [native dialog contract](references/p0-runtime.md#native-dialogs). Verify exclusive control across clients. Only the official MCP can act on the exact approved prompt. Keep unapproved prompts open and stop without repeating the trigger.

Keep credentials, hidden page data and unapproved visible content outside model input. Keep browser traffic native. Follow the approved action count and stop boundary.

When reviewing an action, compare [technical observations](references/p0-runtime.md#technical-observations-during-a-step) with the approved object and required results. Keep the original negative input. Separate an unconfirmed write from any display failure and do not resubmit.

For a creation case that calls a listed review, follow [linked cases](references/p0-runtime.md#linked-cases) before reserving the batch.

For successive approved writes to one fixed object, read [consecutive approved writes](references/p0-runtime.md#consecutive-approved-writes) before reserving the case. Recheck data, recipients, current state, permission and budget at every action. Keep a display failure or pending message independent from the actual effect. Stop on invalid or uncertain prerequisites.

For required readability, missing observation channels, screenshot timing or a separately permitted read-only navigation recovery, follow [coverage and recovery](references/p0-runtime.md#coverage-and-recovery). Never infer readable text from DOM text alone or use navigation recovery to repeat a write.
