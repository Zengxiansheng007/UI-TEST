# CR-20261212-404 - Technical impact

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff / references-and-assets / core-skill-md |
| Source | UI-TEST #114 T04, N02 N04 N05 N08 |
| Baseline | 4d84ab5 and T03 9a40f0d |
| Author | Codex |
| Related Records | CR-20261212-100, CR-20261212-403 |

## Summary

Distinguish script and console observations, required detail results, missing proof and conflicting writes.

## Context And Problem

A successful page state could conceal two opposing replies. No separate record identified timing, technical channels or required related outcomes.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/technical.cjs, scripts/technical.py, scripts/chrome_page.cjs, scripts/chrome_step.cjs, scripts/write_result.cjs, scripts/publish.py, tests/, SKILL.md, references/p0-runtime.md | Chrome step | Distinguish script and console observations, required detail results, missing proof and conflicting writes. |

## Decision And Alternatives

Reuse the passive observer, existing step evidence and the T03 occurrence identity. Do not introduce a new executor or an active verification request.

## Detailed Change

Duplicate requests no longer prove a single successful write. Preserve main acceptance independently from the required fields. A conflicting or uncertain write stops dependent actions. A confirmed rejection of the original negative input needs the approved evidence of no write.

## Impact Analysis

Chrome only. Existing sealed deliveries keep their previous evidence shape. A page-scoped script exception without a proved business link can prompt review but cannot overturn a business result by itself.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Controlled observation | node --test technical.test.cjs and write_receipt.test.cjs | 10 passed | T04 green2.log |
| Controlled publication | pytest test_technical.py test_write_result.py | 26 passed before HTML extension | T04 green2-py.log |
| Daily report | pytest test_technical.py | Verify actual generated HTML | T04 green3.log |
| Package and sensitive scan | validate_create_skill.py --require-change-records and scoped diff scan | Candidate checks tracked with the ticket | T04 validation.log |

## Safety And Privacy

No console text, error stack, headers or full network bodies are exported by the technical observer. Only approved object and boolean facts are projected. No interception, replay or external model call.

## Risks And Follow-up

The controlled fixtures cannot demonstrate real browser events. Validate against the independent local application ledger during the allocated serial browser trial. No installation or host promotion.

Refs: UI-TEST #114 T04.

## Serial and integration checks

Local Chrome on 06cb34a produced 11 distinct reports. One approved click per scenario yielded 12 page fetches and 12 logical requests. The application ledger recorded 16 POST arrivals and 6 stored rows. Each disconnect had one click and one failed browser request but three server arrivals. The check equating fetches with arrivals failed in both cases. Original traces were retained and each layer was compared separately. Both writes remain unknown to the browser. No user action was repeated.

Missing auxiliary listeners originally disrupted the independent feedback fixture. Guard subscription and cleanup. The merged T03 fixture keeps CLI output separate from the test runner. The last-step refusal and partial failure initially counted as interrupted. They now count as complete without passing. Uncertain writes and unfinished suffixes remain interrupted. Reissued both affected HTML reports from isolated copies with unchanged input hashes.

Merged regression on the T03 and T08 interfaces passed 11 Node tests and 45 Python tests. See T04 merged-node.log, merged-python.log, corrected/verified.json and final-validation.log. No production actions or installation.
