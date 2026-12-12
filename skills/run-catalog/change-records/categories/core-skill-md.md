# Core Skill

## Purpose

Track changes to the skill entry and operating instructions.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-102 | 多例计划登记与缺证定位 | fixed | 查询沿用证据核查，损坏的受阻记录必须列为缺证。 | applied |

- [CR-20261212-109 · Catalog lookup and replay](../entries/2026/2026-12/CR-20261212-109-catalog-replay.md)

- CR-20261209-288 · 双路线探索目录

## Detailed Records

### CR-20261212-102 - 多例计划登记与缺证定位

- Section changed: core-skill-md
- Before: 登记查回只查顶层计划身份，多例误报缺少执行版本。
- After: 在已核对摘要的批准清单逐例匹配，保留实际派发数和原件位置，尝试损坏时列缺口。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

- [CR-20261209-288 · 双路线探索目录](../entries/2026/2026-12/CR-20261209-288-dual-exploration-catalog.md)

### CR-20261212-109 - Catalog lookup and replay

- Section changed: core-skill-md
- Before: The reader could omit missing evidence and could not reverse search an unbound Chrome plan.
- After: Explain business lookup, local start date, report and source verification.
- Why: UI-TEST #109 requires the same historical identity in new sessions and reconstructed catalogs.
- Impact: Retains stage identifiers and reads original artifacts for verification.
- Validation: See local #109 focused tests, runtime receipts and isolated rebuild.
- Detail record: [CR-20261212-109 · Catalog lookup and replay](../entries/2026/2026-12/CR-20261212-109-catalog-replay.md)
