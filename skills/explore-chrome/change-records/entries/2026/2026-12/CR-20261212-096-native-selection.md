# CR-20261212-096 - Native selection by heading

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance, core-skill-md, references-and-assets |
| Source | [UI-TEST #96](https://github.com/Zengxiansheng007/UI-TEST/issues/96) |
| Baseline | c4596b3b999816f4b59fe31736a405693eabd9e4 |
| Author | Codex |
| Related Records | CR-20261212-096 in the companion ui-test package |

## Summary

Match a unique visible native dropdown under the approved heading and retain separate selection and label evidence.

## Context And Problem

Plans required a technical target and missing field labels blocked value-only evidence.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/chrome_page.cjs, scripts/chrome_step.cjs, scripts/native_selection.cjs, scripts/publish.py, SKILL.md, references/p0-runtime.md and package tests | Chrome P0 | Match a unique visible native dropdown under the approved heading and retain separate selection and label evidence. |

## Decision And Alternatives

Keep the business action in the confirmed plan and map only the official tool invocation to fill. Preserve earlier plan formats and sealed attempts.

## Detailed Change

The main Packet and the separately approved plan must agree on identity, order, action, risk and stated expectations. The selected snapshot UID and the Playwright readback selector are current observations. A required label has a separate result even when the selected option and value are correct.

## Impact Analysis

Direct invocation reserves its own run once. The main entry passes its existing reservation. The adapter stops on unresolved candidates before selection. Default routing, recommendation-only entry and historical results remain unchanged.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Local regression | node --test skills/explore-chrome/tests/native_selection.test.cjs and python -B -m pytest skills/explore-chrome/tests/test_chrome_receipts.py | Passed on ca355d2 | 37 Node tests in explore-chrome and 21 Python checks across the two affected packages |
| Forward scenario | Choose Option 2 under Dropdown and verify value 2 | Controlled selection and ambiguity variants | Local synthetic fixture |
| Host verification | Official MCP and same-tab Playwright | Tracked separately by integration owner | No browser claim from offline checks |

The independent CLI check for prepare retained the approved plan exactly and rejected max_actions=2 before run creation. The first combined runner exceeded its timeout after both suites printed their results. Separate reruns exited successfully.

## Safety And Privacy

Synthetic data only. No credentials, production addresses or raw full-page snapshots are needed in the package. Candidate patch scan found no matching credential patterns. The structural validator with required change records reported zero findings in both packages.

## Risks And Follow-up

This slice covers native single-choice controls in the bound document. Custom widgets and nested frames need their own verified behavior. No package installation or trusted host acceptance is included.

Refs: UI-TEST #94 C01 and C15.
