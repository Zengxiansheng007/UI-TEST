# CR-20261209-287 - Chrome step evidence

| Field | Value |
| --- | --- |
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | [UI-TEST #87](https://github.com/Zengxiansheng007/UI-TEST/issues/87) |
| Baseline | `248303e63845682792b6c49b924ea5e26d6eddaa` |
| Author | Codex |
| Related Records | CR-20261209-285 |

## Summary

Present the actual MCP action receipt, coordinate basis and independent assertions within Chrome exploration steps.

## Context And Problem

A report linked the observation originals and the screenshots. Reading the actual execution required looking up their coordinate and assertion fields in the JSON file.

## Sections Changed

The shared report's step details now display the original MCP tool and reference, CSS and original-image coordinates, and individual control, page or network verdicts when the Chrome step supplies them.

## Decision And Alternatives

The report uses the fields accepted by the Chrome publisher. The stage and original evidence remain the sources of the facts.

## Impact Analysis

Chrome steps that do not supply coordinates still open with their prior evidence. The rendering change applies to steps recorded with the Chrome MCP action actor.

## Validation Evidence

A selected-suite regression publishes and checks coordinate, call reference, original before and failure images, failed page assertion and an unexecuted suffix. Actual local Chrome runs delivered positive and misclick stages through the main UI-TEST entry.

## Safety And Privacy

Use the existing text escaping, source links and screenshot receipts. The renderer reads existing evidence only.

## Risks And Follow-up

Tool call details depend on the reference exposed by the current Chrome host.
