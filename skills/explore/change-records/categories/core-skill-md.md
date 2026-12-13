# core-skill-md

## Purpose

Record changes to core-skill-md.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-507 | core-skill-md | changed | 两条探索路线共用反馈与技术异常判定 | applied |


- CR-20261207-102 · Midscene-led exploration

## Detailed Records

### CR-20261213-507 - 两条探索路线共用反馈与技术异常判定

- Section changed: core-skill-md
- Before: Midscene 普通动作只在声明观察时回读，交互选择未传到执行器，注入构造器一律显示为模型动作。
- After: 在单独和主入口共用的阶段内核对原预期，绑定页面与子文档，按唯一交互候选执行，记录实际执行方、独立回读、两个观察区间、正负向结果与迟到归属。外部回调不能提供标准覆盖。保留旧报告和正式执行来源。
- Why: Web 探索执行一致性与阶段报告 T07
- Impact: 既有运行原件保留。本机构造器匹配只证明加载的 SDK 导出身份，替身不证明模型运行。真实路线、模型授权和安装另验。
- Validation: stage_monitor.test.cjs 六项受控样本、Chrome 关联回归和阶段报告验证。来源、工作树增量扫描与各包结构检查见 T07 本地验证记录。
- Detail record: [CR-20261213-507](../entries/2026/2026-12/CR-20261213-507-web-consistency.md)


- [CR-20261207-102](../entries/2026/2026-12/CR-20261207-102-web-exploration.md) · Bind actions to the selected page, verify both visible fields and naturally observed business responses, preserve fresh failure scenes, and explore only evidenced P1 gaps and their arrival steps.
