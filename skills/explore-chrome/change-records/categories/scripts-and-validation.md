# scripts and validation Change Ledger

## Purpose

Track scripts and validation changes in `explore-chrome`.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-12 | CR-20261212-102 | 未启动例与核对后零派发 | fixed | 发布拒绝缺少核对依据的占位行，保留已核实的空候选、能力缺口和零派发回执。 | applied |
| 2026-12-12 | CR-20261212-101 | Guarded read-only checks | changed | Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof. 以末个获准回读判断完整和通过，批准范围外的步骤仍未执行，正式推进仍受限。 | applied |

| Date | Change ID | Section | Change Type | Summary | Status |
| --- | --- | --- | --- | --- | --- |
| 2026-12-09 | CR-20261209-089 | P1 scripts | changed | Reuse verified Midscene P0 originals in an independently callable Chrome P1 package. | applied |
| 2026-12-09 | CR-20261209-087 | Page and step adapters | changed | Bind to one document, resolve a current UID, observe one actual action and save original scene evidence. | applied |

## Detailed Records

### CR-20261212-102 - 未启动例与核对后零派发

- Section changed: scripts-and-validation
- Before: 原发布把未启动的计划记成受阻尝试，定位失败时未保留候选。
- After: 按有无真实步骤和派发回执分别记录。保存候选和受阻原因，拒绝与空步骤冲突的尝试痕迹。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

### CR-20261212-101 - Guarded read-only checks

- Section changed · scripts-and-validation
- Before · A failed intermediate expectation prevented delivery of later checks.
- After · Allow verified display mismatches to continue within the original read-only scope. Reject missing, repeated and out-of-order proof.
- Why · UI-TEST #114 T01 requires independent progress and result evidence.
- Impact · The Chrome case maintains its existing formal review boundary.
- Validation · Controlled adapter, publication and report regressions.
- Detail record · [Guarded read-only checks](../entries/2026/2026-12/CR-20261212-101-chrome-read-progress.md)

- [CR-20261209-925 · Chrome archive validation and screenshot document checks](../entries/2026/2026-12/CR-20261209-925-chrome-archive-and-binding.md)

- [CR-20261209-089 · Offline P1 evidence comparison](../entries/2026/2026-12/CR-20261209-089-chrome-p1.md)

### CR-20261209-087 - Live page evidence

- Section changed: Page and step adapters
- Before: The P0 client prepared UID actions and collected observations outside the step helper.
- After: Bind to one document, resolve a current UID, observe one actual action and save original scene evidence.
- Why: Issue #87 requires same-page, step-bound evidence and explicit stopped states.
- Impact: The optional step adapter provides normalized evidence to the current Chrome host.
- Validation: See the [detail record](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).
- Detail record: [Live page evidence](../entries/2026/2026-12/CR-20261209-087-live-page-evidence.md).
