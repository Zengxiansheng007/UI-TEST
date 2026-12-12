# downstream-and-handoff Change Ledger

## Purpose

记录 evidence 的 downstream-and-handoff 变更。

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-416 | downstream-and-handoff | changed | 按归档对象核对原图 | applied |
| 2026-12-12 | CR-20261212-102 | 混批步骤证据与缺口 | fixed | 核查已绑定的步骤材料，缺少核对证据时指出原件内的具体缺口。 | applied |

## Detailed Records

### CR-20261212-102 - 混批步骤证据与缺口

- Section changed: downstream-and-handoff
- Before: 交付与独立读取使用不同的空步骤规则。
- After: 核对实际步骤前缀和停点，未启动只给计划和原因指针，已尝试但损坏时返回原件缺口。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

### CR-20261213-416 - 按归档对象核对原图

- Section changed: downstream-and-handoff
- Before: 已裁决的 Chrome 批次在离线环境缺少复核核验。
- After: 离线索引只从本包调用方提供的归档证据获取图片摘要。活动批次仍执行原路径边界。
- Why: UI-TEST #114 T16，N12、N14、N17。
- Impact: 仅隔离归档核验，沿用原判及操作授权。
- Validation: 本机 T16 隔离归档恢复和离线回归，见详情。
- Detail record: [CR-20261213-416](../entries/2026/2026-12/CR-20261213-416-archive-review.md)
