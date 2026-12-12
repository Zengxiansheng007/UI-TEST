# CR-20261212-201 - Preserve original Chrome steps through lookup and confirmation

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | core-skill-md, scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | [UI-TEST #101](https://github.com/Zengxiansheng007/UI-TEST/issues/101), #94 C13 |
| Baseline | f314fce9d4e7b7f655ca0661ce151160afb90641 |
| Author | Codex |
| Related Records | CR-20261212-096, CR-20261212-097, CR-20261212-098 |

## Summary

Use the reviewed parent actions in order. Resolve the query from the current prior result and stop at the unapproved confirmation.

## Context And Problem

A single locator and action receipt could not distinguish filling a field from reading it back or opening a dialog from confirming it.

## Sections Changed

SKILL.md and references/p0-runtime.md describe the plan and handoff. scripts/chrome_step.cjs, scripts/chrome_page.cjs and scripts/step_actions.cjs execute and verify it. scripts/publish.py validates approved actions and returns nested observations. tests/step_actions.test.cjs and tests/test_step_actions.py exercise the public entry points.

## Decision And Alternatives

Read the reserved original in both workflows. Use the selected suite's existing business row resolver. Avoid a separate task-specific click script or a second editable plan.

## Detailed Change

Resolve the named field and current unique query button. Read the exact value and updated condition independently. Require a unique matching row. Track dispatch separately from observation. Reserve each permitted operation once across attempts. A dialog requires a current identity check and terminates this plan before confirmation.

## Impact Analysis

Main Packet click risk, intention and postcondition checks and the approved plan digest remain in use. Existing single-action adapters continue to operate. The report consumer can trace subactions to the parent in original observations. Rendering changes belong to the reporting workstream.

## Validation Evidence

The first controlled run failed because runChromeCase was absent. Controlled Node and Python checks cover query, identity changes, ambiguous targets, altered receipt, action budget and confirmation. The per-ticket local evidence directory is implementation/t101. Browser acceptance is tracked separately by the integration owner.

## Safety And Privacy

Only synthetic inputs are used for offline checks. No customer accounts, host credentials, network interception, model calls, retries or global installations are required.

## Risks And Follow-up

Current support is limited to a named, visible top-level search area and one unique visible task row. Existing results cannot prove a fresh query. Claim files require the same persistent project root and original authorization. Independent host controls and live MCP verification remain separate.
