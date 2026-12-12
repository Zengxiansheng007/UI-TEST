# scripts-and-validation

## Purpose

Track changes to step evidence.

## Outline

- [CR-20261212-113 · Chrome response evidence](../entries/2026/2026-12/CR-20261212-113-linked-feedback.md)

CR-20261127-069 · Standalone exploration

## Detailed Records

### CR-20261209-385 - Chrome step evidence

- Use the shared exploration-stage identity for step indexing and preserve the original observation pointers and unexecuted stage boundary.
- [Detail record](../entries/2026/2026-12/CR-20261209-385-chrome-step-evidence.md)

- [CR-20261127-069 · Standalone exploration](../entries/2026/2026-11/CR-20261127-069-standalone-exploration.md) — Exploration batch publication can index the observations preceding a stop, including a stage with unstarted or blocked empty attempts. Direct requests for missing step material retain the existing error.

### CR-20261212-113 - Chrome response evidence

- Section changed: scripts-and-validation
- Before: Chrome write observations with only interface_result showed a missing response.
- After: Check page identity, object, timing and response attribution before indexing.
- Why: Independent review of #113 found a conflict with the original write receipt.
- Impact: No new requests and no values, headers or bodies in the summary.
- Validation: Chrome receipt regression, stale/foreign cases and existing evidence tests.
- Detail record: [Chrome response evidence](../entries/2026/2026-12/CR-20261212-113-linked-feedback.md)
