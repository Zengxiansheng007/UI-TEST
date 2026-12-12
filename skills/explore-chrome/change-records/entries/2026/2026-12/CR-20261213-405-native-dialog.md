# CR-20261213-405 - Native dialogs

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | core-skill-md, references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #114 T05, N01, N03, N08, N18 |
| Baseline | 8be39d2a09f4db741dce6b7fcd15b8e4774d0c5f |
| Author | Codex |
| Related Records | CR-20261212-403, CR-20261212-404, CR-20261212-201 |

## Summary

Record native browser prompts separately from web feedback and limit any choice to a reserved action.

## Context And Problem

An observer's default behavior can close an unapproved prompt. A blocked renderer cannot reliably supply another snapshot or a DOM read.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md, references/p0-runtime.md | Runtime | Exclusive control and approved scope |
| scripts/chrome_page.cjs, scripts/chrome_step.cjs, scripts/native_dialog.cjs, scripts/feedback.cjs | Browser | Events and blocked-step exit |
| scripts/native_dialog.py, scripts/publish.py | Delivery | Original receipt checks |
| tests/native_dialog.test.cjs, tests/test_native_dialog.py | Regression | Replay, actor, scope and ordering |

## Decision And Alternatives

Use passive browser events and the current MCP action receipt. Only the official tool can make the planned choice. DOM inspection alone cannot establish browser dialog ownership.

## Detailed Change

Match the actual type, message, page and main frame. Preserve opening, choice count, receipt and closure, or an unhandled stop. Keep missing native images explicit. Retain independent postconditions and original write restrictions.

## Impact Analysis

The change affects Chrome exploration. It adds no dependency, model call, server request, release or formal execution eligibility. Historical plans do not grant new choices.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Actions | node --test skills/explore-chrome/tests/native_dialog.test.cjs | Controlled stop, explicit choice and unknown owner | native_dialog.test.cjs |
| Publisher | python -m pytest skills/explore-chrome/tests/test_native_dialog.py | Reject mismatched plan and trigger | test_native_dialog.py |
| Candidate | validate_create_skill.py --require-change-records | See T05 local evidence | explore-chrome |
| Sensitive data | Review and scan changed files | Only local synthetic objects | T05 work record |

The local synthetic Chrome 158 run with MCP 1.15.0 verified the web Modal, alert, approved confirm, accepted prompt and an unhandled independent confirm. A click alone, a preparatory click and a trusted input on separate pages all lacked the browser beforeunload prompt. The last variant observed a trusted DOM event and a positive activation flag even though Chrome reported no gesture. No beforeunload choice was attempted. This remains a real-host coverage gap.

The earlier candidate passed 95 Node and 100 Python checks. After integration the targeted checks included 29 Node and 20 Python checks. Eight original deliveries were reconciled offline without replay. Unstructured input, wrong object, automatic handling and withdrawn approval are controlled negative checks. Only the original browser samples establish actual operations.

## Safety And Privacy

Keep prompt values in the approved local plan. Record a match decision without persisting unsolicited browser text. An unrelated client or operator can still act outside this adapter.

## Risks And Follow-up

Forward test request — query the synthetic task and show the user what happened at its confirmation. Compare real consent, refusal and unapproved stops in the isolated dual-client run. Synthetic coverage and package checks grant no host promotion or production authority.
