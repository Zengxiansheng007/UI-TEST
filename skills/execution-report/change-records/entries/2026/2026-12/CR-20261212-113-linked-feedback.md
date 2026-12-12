# CR-20261212-113 - Linked feedback

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #113, C21 and R02 |
| Baseline | 64a29047b3d7ec031d4e7a639e07e4e1de3087d6 |
| Author | Codex |
| Related Records | CR-20261212-100, CR-20261212-201, CR-20261212-107 |

## Summary

Present step identity, child observations, row comparisons and distinct business conclusions in the Chrome report.

## Context And Problem

A query could only lead to an unapproved dialog. Readers could not reconstruct the selected object from the step text.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| skills/execution-report/scripts/stage_footer.py | Chrome | Present step identity, child observations, row comparisons and distinct business conclusions in the Chrome report. |
| skills/execution-report/scripts/stage_report.py | Chrome | Present step identity, child observations, row comparisons and distinct business conclusions in the Chrome report. |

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
| Structure and records | validate_create_skill.py --require-change-records | See local candidate logs | #113 execution-report-records.log and scan.json |

## Safety And Privacy

Local synthetic records only. No network replay, model call, second submission or installation. No raw logs in the step prose.

## Risks And Follow-up

Browser execution and independent report inspection require the separate ticket receipts. The local checks do not authorize deployment.

## Review repair after 6799906

The original report omitted the pre-query row order and the observation label for reads. The reader now checks the current case, query and write receipt chain before deriving the order from official snapshots. Only the matched row names from the same independent observation and their numeric node IDs are eligible. Missing, cross-page or ambiguous records keep the gap visible. Step text contains no raw snapshot. The derived display data does not modify the observation original.

Affected files include scripts/observations.py, scripts/chrome_order.py, scripts/stage_report.py and tests/test_chrome_review.py. The controlled report regression covers missing evidence, wrong page and current verified order. See #113 red-order.log, green-order.log and repair validation. The evidence Skill separately verifies the network summary. Real report reissue and review are separate from these checks.

## Second independent review after d853fe6

The report displayed row order without a directly accessible original fragment. The stage index now retains only the two previously matched named rows from each linked snapshot with the exact numeric UIDs, snapshot and excerpt hashes, page, step and call identities. Each SHA-256 uses UTF-8. The two original lines retain their indentation and are joined with a single LF, without a final newline. Missing, ambiguous or unverified snapshots do not supply excerpts. The generic evidence command stays redacted. The report reader rederives the optional evidence for the review entry.

Changes cover scripts/__init__.py, scripts/chrome_order.py, scripts/observations.py, scripts/stage_report.py and tests/test_chrome_review.py. See #113 red-excerpt.log, green-excerpt.log, red-review-index.log, green-review-index.log and runtime-excerpt receipts. Only the derived index receives the excerpts. The sealed source, historical indexes and raw logs remain unchanged.
