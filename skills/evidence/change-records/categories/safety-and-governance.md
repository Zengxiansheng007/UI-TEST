# safety-and-governance Change Ledger

## Purpose

记录 evidence 的 safety-and-governance 变更。

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-416 | safety-and-governance | changed | 按归档对象核对原图 | applied |

## Detailed Records

### CR-20261213-416 - 按归档对象核对原图

- Section changed: safety-and-governance
- Before: 已裁决的 Chrome 批次在离线环境缺少复核核验。
- After: 离线索引只从本包调用方提供的归档证据获取图片摘要。活动批次仍执行原路径边界。
- Why: UI-TEST #114 T16，N12、N14、N17。
- Impact: 仅隔离归档核验，沿用原判及操作授权。
- Validation: 本机 T16 隔离归档恢复和离线回归，见详情。
- Detail record: [CR-20261213-416](../entries/2026/2026-12/CR-20261213-416-archive-review.md)
