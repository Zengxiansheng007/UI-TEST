# CR-20261212-097 - Step-scoped passive observation

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | [UI-TEST #97](https://github.com/Zengxiansheng007/UI-TEST/issues/97), C05 and C18 |
| Baseline | c4596b3b999816f4b59fe31736a405693eabd9e4 |
| Author | Codex |

## Summary

Keep one bounded request window, reject duplicate events and compare the approved UI baseline and current condition.

## Context And Problem

Listeners stopped admitting new requests immediately after UI inspection.

## Sections Changed

scripts/step_observation.cjs, tests/passive_window.test.cjs, references/exploration-delivery.md.

## Decision And Alternatives

Reuse the selected suite's observer. Keep UI reads independent of MCP action receipts and wait for the full approved response window to disambiguate multiple matching events.

## Detailed Change

Record the original document, frame if selected, baseline when required, elapsed times and UI and interface verdicts. Recheck an embedded document before acting. Reject an ambiguous frame, unchanged result or duplicate match.

## Impact Analysis

Existing top-level plans retain the same entry. A passive assertion now uses its full declared response timeout. Old stored attempts are unchanged.

## Validation Evidence

Offline Node tests cover delayed natural events, wrong frames, prior requests, duplicate events, timeout and cancellation. Python receipt tests check approved frames and reject changed identities and stale results. Local validation passed for 46 Node tests, 10 Python tests and two synthetic prepare CLI cases. Both packages passed validate_create_skill.py --require-change-records with no findings. The CLI receipt is retained with the ticket evidence under t97/verification-02/result.json.

## Safety And Privacy

Synthetic identifiers only. No request bodies or raw responses are added to receipts. No interception, retry or API polling. The scoped credential and private-key scan returned no matches.

## Risks And Follow-up

A background action with an indistinguishable signature cannot support attribution. Host qualification for real MCP actions and browser regression remains separate from these offline tests.
