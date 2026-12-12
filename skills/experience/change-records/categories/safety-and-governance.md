# safety-and-governance

## Purpose

记录 safety-and-governance 变动。

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-412 | safety-and-governance | changed | 限制记住范围，引用不改当前结论、次数或权限。 | validated |

## Detailed Records

### CR-20261213-412 - 限定 Chrome 异常历史裁决的跨批引用

- Section changed: safety-and-governance
- Before: 原查询仅支持通用经验和策略。
- After: 限制记住范围，引用不改当前结论、次数或权限。
- Why: #114 N15 要求准确核对来源和有效范围。
- Impact: 只返回参考，旧策略接口保留。
- Validation: 见 T12 离线受控报告测试和包校验。
- Detail record: [CR-20261213-412](../entries/2026/2026-12/CR-20261213-412-anomaly-experience.md)
