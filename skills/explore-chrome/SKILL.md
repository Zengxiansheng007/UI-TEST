---
name: explore-chrome
description: Explore confirmed Web UI P0 steps and P1 evidence gaps with official Chrome DevTools MCP and same-tab Playwright verification. Use for an explicit Chrome round from ui-test or an independently authorized Chrome P0 or P1 call.
---

# Chrome Web exploration

For P1, first follow the [P1 comparison and delivery](references/p1-runtime.md) using the complete draft and an original Midscene or Chrome attempt. Deliver a fully covered draft immediately. For remaining gaps, use the subset selected by the local P1 script with the Chrome execution steps below, then return the review handoff. An independent call returns after this delivery.

1. Confirm the current Packet, step order, target, synthetic or approved data, observable results and authorization stop. For an independent call, reserve a fresh approved run. For a main workflow handoff, use its reserved run. Read the [runtime and receipt contract](references/p0-runtime.md) for tool binding, plan and publication.
2. Check that the current host exposes the official MCP tools required by the current step. Use the [official guide registry](references/official-guides.md) to select only the applicable guides and record their use. Check the selected page and bind Playwright to that document. Stop and return the affected step and unexecuted suffix if a required capability or page identity is unavailable.
3. Take a current snapshot of the selected tab and resolve the confirmed visible business target. Use the fresh UID and explicit page ID in the official MCP action. Use Playwright only for scoped independent readback and passive observations on the same tab. Compare the actual result with the approved expectation before advancing. For a guarded read-only case, use the [ordered case adapter](scripts/chrome_step.cjs) described in the runtime contract. Retain display mismatches while the same object and all prerequisites remain confirmed. Stop before any unapproved step.
4. Record who found the target, who acted, who verified, the actual result and the source evidence. Capture the original viewport for UI changes or a failure when authorized. Record a concrete reason when a capture is unavailable. An action with uncertain effect ends the attempt without retry.
5. Publish through the shared stage delivery and return the observations, step evidence, stage record, offline report and any stop reason. End the independent call here. The main Skill decides whether to advance.

## Validation

Use the linked runtime contract for [P1 comparison](scripts/p1_exploration.cjs) or [stage publication](scripts/publish.py). Confirm the delivery resolves to the selected case and attempt, including the stop when present.

## Safety

Keep credentials, hidden page data and unapproved visible content outside model input. Keep browser traffic native. Follow the approved action count and stop boundary.
