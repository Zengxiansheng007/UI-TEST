---
name: explore-chrome
description: Explore confirmed Web UI steps on a bound Chrome business tab using the current host's official Chrome DevTools MCP and same-tab Playwright verification. Use for an explicit Chrome round from ui-test or an independently authorized Chrome P0 call.
---

# Chrome Web exploration

1. Confirm the current Packet, step order, target, synthetic or approved data, observable results and authorization stop. For an independent call, reserve a fresh approved run. For a main workflow handoff, use its reserved run. Read the [runtime and receipt contract](references/p0-runtime.md) for tool binding, plan and publication.
2. Check that the current host exposes the official MCP tools required by the current step. Use the [official guide registry](references/official-guides.md) to select only the applicable guides and record their use. Check the selected page and bind Playwright to that document. Stop and return the affected step and unexecuted suffix if a required capability or page identity is unavailable.
3. Take a current snapshot of the selected tab and resolve the confirmed visible business target. Use the fresh UID and explicit page ID in the official MCP action. Use Playwright only for scoped independent readback and passive observations on the same tab. Compare the actual result with the approved expectation before advancing.
4. Record who found the target, who acted, who verified, the actual result and the source evidence. Capture the original viewport for UI changes or a failure when authorized. Record a concrete reason when a capture is unavailable. An action with uncertain effect ends the attempt without retry.
5. Publish through the shared stage delivery and return the observations, step evidence, stage record, offline report and any stop reason. End the independent call here. The main Skill decides whether to advance.

Keep credentials, hidden page data and unapproved visible content outside model input. Keep browser traffic native. Follow the approved action count and stop boundary.
