# downstream-and-handoff

## Purpose

记录 downstream-and-handoff 相关变更。

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-535 | downstream-and-handoff | changed | 已确认测试 POC 留存业务原文并隔离认证画面 | applied |


## Detailed Records

### CR-20261214-535 - 已确认测试 POC 留存业务原文并隔离认证画面

- Section changed: downstream-and-handoff
- Before: 计划一律要求打码，现场读数可被替换，采集可能遮蔽业务名或保存登录画面。
- After: 计划与已批准请求核对同一测试项目和来源，登录专用本机路径与业务回读分离，采集前后复查边界，无法隔离则记录缺证停点。历史标记保持。
- Why: Web 探索执行一致性与阶段报告 T35
- Impact: 既有运行原件保留。首例只读交互路径。实际服务输入与其他取图入口分别验收。未作安装。
- Validation: test_poc_evidence.py 覆盖 16 项，瞬时失效另见 green-transient.log。原计划、交互与 Packet 回归见 T35 的 green-plan.log、green-runtime.log。受控页面另验。
- Detail record: [CR-20261214-535](../entries/2026/2026-12/CR-20261214-535-web-consistency.md)
