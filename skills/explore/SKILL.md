---
name: explore
description: Run an independently authorized Midscene exploration from an existing plan and page and return the observations, step evidence, stage record and offline report. Use for semantic browser exploration, prompt packet shaping, weak locator discovery, visible-state observation, and preserving successful or failed exploration strategies before deterministic Playwright verification. 独立 Midscene 探索动态目标、交互式选择和关联用例，交付后返回。
---

# UI Test Explore

本轮遇到[动态目标、交互式选择或关联用例](references/exploration-delivery.md#special-exploration-paths)，先按该说明核对适用能力和停点。

## Purpose

Use Midscene as the first visual exploration layer and preserve what it learns for later verification.

## Operating Rules

执行模型动作前按[逐次模型请求](references/first-consent.md#midscene-逐次模型请求)配置本轮主备组合。复核 [SDK 传输记录](scripts/model_destination.cjs)与实际回读，故障仅在获准的模型请求内处理，不能重放页面动作。

For every live exploration, including one-off callbacks and reused fixtures, follow the shared live browser traffic rules linked in [the delivery contract](references/exploration-delivery.md). Leave HTTP, WebSockets and service workers untouched.

- Execute confirmed P0 business steps through the stage's page-bound Midscene agent. Mark stable setup as preparation. When the menu or login is under test, perform that action this attempt and verify its resulting state.
- Within the approved model and data scope, send the full original business viewport with no privacy filtering. For a confirmed test-data POC preserve local business originals without any added mask. Legacy projects keep local report masks. Verify the actual viewport and request at each transmission and the unique hit before every POC action. Pause on unapproved input or an ambiguous target.
- Keep credentials, cookies, tokens and hidden DOM out of model input. Restore a credential-bearing login through the approved local setup before exploring.
- Every Midscene action that claims success needs a planned deterministic verification. Use the ordered page steps in the delivery contract for both planned and interactive execution. Preserve the original expectation and inspect feedback and technical coverage separately. A substitute, a model read or a script click cannot attest a real Midscene action. A reported SDK call still requires independent evidence of the actual model and approved viewport.
- If Midscene returns `passed` but URL, selected state, input value, route, visible content, or API evidence disagrees, record the observed difference, stop dependent steps and return the stage report for review.
- For a linked approval, use the ordered page-step contract and the original business object through the return point. Before every write, check current authority and remaining allowance. On re-entry reconcile the saved attempt and live fields. Never repeat a possibly dispatched action or send after an unresolved approval.
- Consume the generated Midscene View and current Source/build fingerprints; do not maintain a separate manually edited case body.
- Pass the active page, current packet, session and target configuration through exploration_entry_decision for ModuleReadyContext 2.0. A verified current-session context can supply the starting point for field tests. For a navigation test, bind the approved starting state before its first tested action. It never authorizes formal Playwright to skip login/menu Flow.
- Persist exploration output only in a governed `D:\UI-Test\_tmp` or run staging path selected by Path Planner.

For a completed P1 draft, call runP1Exploration using [the P1 comparison and handoff contract](references/p1-exploration.md). Return its p1_handoff for review.

主入口按原步骤组织多个语义动作时，按[交互动作与模型数据边界](references/exploration-delivery.md#interactive-actor)绑定真实页面代理。交回每次动作的摘要，继续使用标准同页核验、双通道监测和阶段报告。

## Workflow

1. Read the incoming `ui-test-packet`. 独立发起或承接 POC 时，先按[首次授权与操作清单](references/first-consent.md)核实用户指令、实际动作和分项决定。按同页的项目许可约定核对本机项目，区分查看、当次要求与批准范围。变更许可时按同页的差异和撤销规则办理，派发前核对最新依据。
2. Convert test intent into concise Midscene prompts with operation, target, constraints, expected visible state, and forbidden actions.
3. Prefer stage-based exploration: login state, project switch, module entry, page or modal open, form recognition, form fill, submit/result.
4. Record successful strategy, failed strategy, reason, retry, and fallback candidate.
5. Supply the complete ordered page steps in [the batch fixture runner](scripts/exploration_stage.cjs) using [the delivery contract](references/exploration-delivery.md). Return report_url, observations, step_evidence and stage_record with coverage and any stop. The legacy next_action is a suggestion for the main Skill. End the standalone call here.

When preparing observations for the caller, compare the existing visible observations with the cases’ intended assertions. Document the affected cases, shared business object, read and write, assertion at risk, and evidence references. Use only HTTP traffic naturally produced by authorized UI actions. Never issue or replay a request for this check. Return any concrete risks to the caller, which owns cross-stage decisions. Read the shared-state procedure in the selected main Skill.

## Validation

- Prompt includes target, visible anchor, allowed operation, expected state, and forbidden actions.
- Repeated failures preserve root cause and changed variable.
- For original_case version 1.3, use the selected Midscene agent to observe and assert each business result through [native checks](scripts/native_results.cjs). Keep the original order. Require model consent even for a read. Do not add queries, replace a missing assertion with a script or repeat an uncertain action. Keep optional Playwright diagnostics separate. Earlier plans retain their deterministic checks.

Read [the Midscene prompt rules](references/midscene-prompt-rules.md) before preparing model-facing operations.

## Safety

Verify explicit authorization before sending private-page visible content to a model or performing an R2 action. Combine missing permissions into one request. Record any separate approval required by the active host. Never send credentials or hidden state, and never treat exploration output as write approval or final business proof.
