# scripts-and-validation

## Purpose

记录 scripts-and-validation 变动。

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-418 | scripts-and-validation | fixed | 异常经验的完整适用范围 | validated |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-412 | scripts-and-validation | changed | 沿用查询入口，核对来源、时序、冲突和逐条件反例。 | validated |

## Detailed Records

### CR-20261213-418 - 异常经验的完整适用范围

- Section changed: scripts-and-validation
- Before: 登记只接受项目、环境及模块，适用条件不完整。
- After: 登记和检索使用项目及八项单列范围，来源和有效期独立核对。旧材料缺字段保留原件且不引用。
- Why: #114 终评发现。
- Impact: 仅限既有入口，保留原始记录。
- Validation: scope-green.log，详见详情。
- Detail record: [CR-20261213-418](../entries/2026/2026-12/CR-20261213-418-review-fixes.md)


### CR-20261213-412 - 限定 Chrome 异常历史裁决的跨批引用

- Section changed: scripts-and-validation
- Before: 原查询仅支持通用经验和策略。
- After: 沿用查询入口，核对来源、时序、冲突和逐条件反例。
- Why: #114 N15 要求准确核对来源和有效范围。
- Impact: 只返回参考，旧策略接口保留。
- Validation: 见 T12 离线受控报告测试和包校验。
- Detail record: [CR-20261213-412](../entries/2026/2026-12/CR-20261213-412-anomaly-experience.md)
