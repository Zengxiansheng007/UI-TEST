# scripts-and-validation

## Purpose

Track changes to step evidence.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-102 | 混批步骤证据与缺口 | fixed | 核查已绑定的步骤材料，缺少核对证据时指出原件内的具体缺口。 | applied |

CR-20261127-069 · Standalone exploration

## Detailed Records

### CR-20261212-102 - 混批步骤证据与缺口

- Section changed: scripts-and-validation
- Before: 交付与独立读取使用不同的空步骤规则。
- After: 核对实际步骤前缀和停点，未启动只给计划和原因指针，已尝试但损坏时返回原件缺口。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

### CR-20261209-385 - Chrome step evidence

- Use the shared exploration-stage identity for step indexing and preserve the original observation pointers and unexecuted stage boundary.
- [Detail record](../entries/2026/2026-12/CR-20261209-385-chrome-step-evidence.md)

- [CR-20261127-069 · Standalone exploration](../entries/2026/2026-11/CR-20261127-069-standalone-exploration.md) — Exploration batch publication can index the observations preceding a stop, including a stage with unstarted or blocked empty attempts. Direct requests for missing step material retain the existing error.
