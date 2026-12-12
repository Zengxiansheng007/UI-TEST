# CR-20261212-101 - Guarded read-only checks

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, downstream-and-handoff, references-and-assets, safety-and-governance |
| Source | UI-TEST #114 T01, REQ-001/003/004/007, N06/N11/N18 |
| Baseline | c4596b3b999816f4b59fe31736a405693eabd9e4 |
| Author | Codex |
| Related Records | CR-20261209-925, CR-20261209-287 |

## Summary

Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof.

## Context And Problem

The previous publisher rejected failure followed by success and equated terminal success with completion. A display mismatch must survive a successful detail read.

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md, references/p0-runtime.md, scripts/chrome_page.cjs, scripts/chrome_step.cjs, scripts/publish.py, tests/ | Chrome observations | Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof. |

## Decision And Alternatives

Reuse the selected document, Playwright readback, snapshot adapter and offline renderer. Keep unguarded steps under the old stop rule. No new dependency or Skill is needed.

## Detailed Change

The read-only plan binds a unique object and ordered targets. Preserve failed expectations and recompute eligibility to continue at publication. Aggregate completion once per case and branch across attempts. Any known failure precludes a pass. Keep the main workflow review boundary intact.

## Impact Analysis

The change is scoped to Chrome. The existing V5 and Midscene sources retain their original status semantics. Existing sealed originals can be compared in their original shape.

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Regression | node --test skills/explore-chrome/tests/*.test.cjs | 39 passed, controlled | chrome_case.test.cjs and chrome_page.test.cjs |
| Publication and report | python -m pytest skills/explore-chrome/tests skills/execution-report/tests skills/ui-test/tests/test_exploration_route.py | 30 passed, controlled | test_chrome_progress.py covers middle, end, pass, prerequisite loss, stop and attempts |
| Skill | validate_create_skill.py --require-change-records | validated-candidate | Zero P0, P1 and P2 findings |
| Sensitive data | Inspect changed files for credentials and private data | zero matches | Staged diff and loopback fixtures |

## Safety And Privacy

This is local candidate validation only. No live business action, network request, external model, global installation or host promotion. The caller limits captured identifiers to authorized non-sensitive fields.

## Risks And Follow-up

The integration owner runs both official Chrome entry points with independent same-tab verification. Forward test request — read the title, display format and details of one synthetic object, then return the report with the observed evidence. The controlled fixtures do not qualify the real host.
