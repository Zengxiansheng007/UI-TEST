# CR-20261212-097 - Frame-bound Chrome readback

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff, core-skill-md |
| Source | [UI-TEST #97](https://github.com/Zengxiansheng007/UI-TEST/issues/97), C05 and C18 |
| Baseline | c4596b3b999816f4b59fe31736a405693eabd9e4 |
| Author | Codex |

## Summary

Bind the approved frame across the MCP snapshot, Playwright readback and natural response. Validate the evidence at publication.

## Context And Problem

Top-level locators and snapshot matching could not isolate an embedded business document.

## Sections Changed

scripts/chrome_page.cjs, scripts/chrome_step.cjs, scripts/publish.py, tests/chrome_page.test.cjs, tests/frame_scope.test.cjs, tests/test_frame_receipt.py, SKILL.md, references/p0-runtime.md.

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

## C05 review repair after d4c9fe6

The offline review counterexample selected a button under /other while recording /panel. The accessible name of the other iframe matched the approved owner's title. The first candidate used the name alone when filtering the MCP snapshot.

The adapter now requires one matching iframe name and one RootWebArea with the approved document URL in that subtree. Playwright independently rejects another child with the same URL, even if that peer is omitted from the snapshot. Missing identity evidence stops the operation. This conservative rule also blocks legitimate same-URL siblings until a stronger identity can be proven.

On d4c9fe6, review-frame-mismatch.cjs reported one simulated click with UID 6. Six of seven additional negative cases exposed incorrect dispatch. The unchanged counterexample now reports zero clicks. All 24 affected Node tests passed, including alias, same URL, colliding names, missing root, wrong URL, multiple roots and a hidden peer. The earlier CLI checks apply to the unchanged preparation command. Browser qualification is recorded separately by the integration owner.
