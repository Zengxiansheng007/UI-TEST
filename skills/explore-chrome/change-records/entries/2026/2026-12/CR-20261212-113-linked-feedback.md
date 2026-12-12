# CR-20261212-113 - Linked feedback

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff, references-and-assets, safety-and-governance |
| Source | UI-TEST #113, C21 and R02 |
| Baseline | 64a29047b3d7ec031d4e7a639e07e4e1de3087d6 |
| Author | Codex |
| Related Records | CR-20261212-100, CR-20261212-201, CR-20261212-107 |

## Summary

Bind a single write to the current query and record later read-only feedback independently.

## Context And Problem

A query could only lead to an unapproved dialog. Readers could not reconstruct the selected object from the step text.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/explore-chrome/references/p0-runtime.md | Chrome | Bind a single write to the current query and record later read-only feedback independently. |
| skills/explore-chrome/scripts/chrome_step.cjs | Chrome | Bind a single write to the current query and record later read-only feedback independently. |
| skills/explore-chrome/scripts/publish.py | Chrome | Bind a single write to the current query and record later read-only feedback independently. |
| skills/explore-chrome/tests/step_actions.test.cjs | Chrome | Bind a single write to the current query and record later read-only feedback independently. |
| skills/explore-chrome/tests/test_step_actions.py | Chrome | Bind a single write to the current query and record later read-only feedback independently. |

## Decision And Alternatives

Reuse the approved query, row ownership, original passive observer, case-local previous step and shared stage renderer.

## Detailed Change

The direct branch permits one dispatch and records a separate read-only page observation. Acceptance does not imply delivery. The confirmation branch retains its original stop.

## Impact Analysis

The renderer consumes the sealed observations. No new report entry or stage is created. Ordinary runs and formal V5 retain their existing result sources.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Reserved and independent steps | node --test | See local regression | #113 green-guards2.log |
| Publication and rejection | pytest, runtime-verify | See controlled CLI evidence | #113 green-render.log and runtime receipts |
| Structure and records | validate_create_skill.py --require-change-records | See local candidate logs | #113 explore-chrome-records.log and scan.json |

## Safety And Privacy

Local synthetic records only. No network replay, model call, second submission or installation. No raw logs in the step prose.

## Risks And Follow-up

Browser execution and independent report inspection require the separate ticket receipts. The local checks do not authorize deployment.
