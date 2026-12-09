# CR-20261209-925 - Chrome archive and same-tab evidence

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | core-skill-md, references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | [UI-TEST #84](https://github.com/Zengxiansheng007/UI-TEST/issues/84) integration review |
| Baseline | `1b9175ed4a3c87d8889037f2d737c8eda9a45ea6` |
| Author | Codex |

## Summary

Bind publication to the independently stored preparation hash and check the full receipt before writing images. The standalone preparation and publication commands accept one ordered batch. The verifier follows same-origin navigation after an approved action on the original CDP target. Chrome P1 can select Chrome P0 proof.

## Context And Problem

Rejected receipts could change image provenance, and the incoming receipt supplied its own plan hash. A same-tab navigation ended the original document binding, and normal publication accepted one case.

## Sections Changed

| File | Change |
|---|---|
| scripts/publish.py | Validate and seal single or multiple approved attempts without modifying sealed originals. |
| scripts/chrome_page.cjs and scripts/chrome_step.cjs | Separate initial document identity from same-target post-action readback and capture. |
| scripts/p1_exploration.cjs and references/ | Verify same-route P0 sources and document normal execution. |

## Decision And Alternatives

Keep the approval receipt with the reserved run. Validate the complete batch before persistence. Track the original target across the approved action, and keep the package's coverage judgment local.

## Impact Analysis

Existing sealed runs can return their complete delivery without rewriting it. Incomplete archives without the preparation hash require inspection. A new batch enters through the standalone Chrome CLI. Host-driven UI qualification remains in its own acceptance records.

## Validation Evidence

Chrome receipt Python regressions cover changed plans, image conflicts, idempotent historical delivery and the real batch CLI. Node regressions cover same-tab navigation, replacement rejection and direct same-route P1.

## Safety And Privacy

The regressions use local synthetic data. The candidate carries no account, credential, or private service data.

## Risks And Follow-up

Use the candidate-bound acceptance record for availability of host-provided browser tools.

## Follow-up against 427621702fea774620aa96f3599dd5c60a20b354

Chrome P1 compares the normalized approved target URL to the Chrome P0 plan and browser binding or to Midscene P0's verified scope dependency. A historical page mismatch or absent URL leaves the matching written step as an evidence gap. A screenshot after completed readback stays bound to that document and is discarded if the identity changes across capture. An uncertain action can still collect the available scene from the original same-origin tab.

Controlled regressions compared both sources against a different path, fragment, query, origin and port and checked same-page references and a legacy scope omission. Passed and failed readbacks each rejected a second navigation before or during image capture while retaining the readback and missing-image reason. The cases use synthetic values and loopback or reserved example addresses. The existing Midscene P1 offline entry has no approved current URL parameter.

The adapter also checks the document at the end of independent readback. A controlled run used the production step adapter, page binding and passive response watcher. The ordinary first navigation produced a verified image. A second navigation after reading visible text and before the response completed left the action outcome unknown, kept its receipt and recorded why the original could not be captured.
