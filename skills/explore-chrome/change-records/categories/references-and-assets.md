# references and assets Change Ledger

## Purpose

Track references and assets changes in `explore-chrome`.

## Outline

- 2026-12-12 · CR-20261212-102 · 未启动例与核对后零派发 · applied

| Date | Change ID | Section | Change Type | Summary | Status |
| --- | --- | --- | --- | --- | --- |
| 2026-12-09 | CR-20261209-089 | P1 reference | changed | Add the independent Chrome P1 runtime and review handoff instructions. | applied |
| 2026-12-09 | CR-20261209-087 | Runtime reference | changed | Document the local bridge API and eligible screenshot evidence. | applied |

## Detailed Records

### CR-20261212-102 - 未启动例与核对后零派发

- Section changed: references-and-assets
- Before: 原发布把未启动的计划记成受阻尝试，定位失败时未保留候选。
- After: 按有无真实步骤和派发回执分别记录。保存候选和受阻原因，拒绝与空步骤冲突的尝试痕迹。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

- [CR-20261209-925 · Chrome P0 screenshot and P1 page identity contracts](../entries/2026/2026-12/CR-20261209-925-chrome-archive-and-binding.md)

- [CR-20261209-089 · Offline P1 evidence comparison](../entries/2026/2026-12/CR-20261209-089-chrome-p1.md)

### CR-20261209-087 - Live page evidence

- Section changed: Runtime reference
- Before: The P0 client prepared UID actions and collected observations outside the step helper.
- After: Document the local bridge API and eligible screenshot evidence.
- Why: Issue #87 requires same-page, step-bound evidence and explicit stopped states.
- Impact: The optional step adapter provides normalized evidence to the current Chrome host.
- Validation: See the [detail record](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).
- Detail record: [Live page evidence](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).
