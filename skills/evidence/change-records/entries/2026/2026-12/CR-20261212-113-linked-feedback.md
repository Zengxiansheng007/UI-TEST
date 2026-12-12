# CR-20261212-113 - Chrome response evidence

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | evidence |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | Independent review of #113, R02 |
| Baseline | 679990624aeed1118d0e0d6b38edbc2fa16950a6 |
| Author | Codex |
| Related Records | CR-20261209-385 |

## Summary

Project the same-document passive response from Chrome write observations.

## Context And Problem

A matched Chrome business response was marked missing when no legacy network_evidence existed.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/__init__.py | build_index | Index a verified passive write response. |
| tests/test_evidence_entry.py | Public reader | Check unique same-object response and negative cases. |

## Decision And Alternatives

Keep explicit session evidence authoritative. Use Chrome document identity only when explicit network evidence is absent.

## Detailed Change

Validate the page and document, actor, one dispatch, ordered natural request and response, one match and the same business object. Retain source, status and a slash-separated path relative to the original observations.

## Impact Analysis

No change to formal V5 or Midscene evidence. Unknown or incomplete attribution remains missing.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Controlled receipt, mismatches and privacy | pytest | 4 passed | #113 green-index.log |
| Original receipt | inspect_steps.py | One attributed response | #113 index-c113a.json |
| Skill and sensitive scan | validate_create_skill.py --require-change-records | See repair logs | #113 repair validation |

## Safety And Privacy

Never replay a request or expose values, headers or response bodies. A status code alone is not proof of a business outcome.

## Risks And Follow-up

The new projection covers the existing boolean acceptance contract. Other response formats remain outside this scope.
