# core-skill-md

## Purpose

Record changes to core-skill-md.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-101 | Guarded read-only checks | changed | Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof. | applied |

- CR-20261209-089 · Offline P1 evidence comparison

## Detailed Records

### CR-20261212-101 - Guarded read-only checks

- Section changed · core-skill-md
- Before · A failed intermediate expectation prevented delivery of later checks.
- After · Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof.
- Why · UI-TEST #114 T01 requires independent progress and result evidence.
- Impact · The Chrome case maintains its existing formal review boundary.
- Validation · Controlled adapter, publication and report regressions.
- Detail record · [Guarded read-only checks](../entries/2026/2026-12/CR-20261212-101-chrome-read-progress.md)

- [CR-20261209-925 · Chrome archive and same-tab evidence](../entries/2026/2026-12/CR-20261209-925-chrome-archive-and-binding.md)

- [CR-20261209-089](../entries/2026/2026-12/CR-20261209-089-chrome-p1.md)
