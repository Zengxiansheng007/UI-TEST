# CR-20261227-756 - 按接续创建的初判与封窗顺序复核写后凭证

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3、运管 #140 验收 5 与 7、W14 两轴退修 |
| Baseline | 35fb553eecabfc8787ae9122bc32c4454a4b9891 |
| Author | Codex |
| Related Records | CR-20261227-755 |

## Summary

按接续创建的初判与封窗顺序复核写后凭证。保留追加请求及被撤回的自然归属，按实际停点交付。

## Context And Problem

初判时取得唯一自然受理。后续网页请求可使同窗出现更多匹配，或将已有匹配改记为归属不明。重开只看最终流量会误拒已核写后事实。登记晚于封窗时，身份读值还可能被错误接纳。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs、scripts/interactive.cjs | 被动观察、写入收尾 | 记录取流量的时点和序号，保留降级前的原始受理依据。 |
| scripts/ui_test_core/interactive_projection.py | 接续核验 | 复核原请求、后续增量、三段记录和封窗时间。 |
| references/interactive-exploration.md | 即时核验 | 说明初判、最终未知及旧版兼容。 |
| tests/native_stop.test.cjs、tests/test_native_interactive.py | 接续批次 | 覆盖初判与封窗间追加、封存交付和篡改对照。 |

## Decision And Alternatives

复用现有监测窗口、同页核验及封存摘要。快照序号用于区分同毫秒的不同请求。不能仅按最终请求数决定是否允许第三段。

## Detailed Change

对受理后转未知的接续创建，按初判快照核对请求的写入编号、时间、受理事实及对应的页面判据。按最终流量核对额外请求和候选撤回，同时限定写后读值上界。未获确认的对象不向后释放。

## Impact Analysis

只影响交互式接续写入的核验和交付，不增加动作、审批、读值或网络操作。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原始退修 | pytest 真实运行器合成输入 | 四种追加均被拒，单请求对照通过 | red.log |
| 时序 | 原行内存副本 | 封窗后、登记前身份读值被误接收 | time-red-2.log |
| 回归 | node --test、pytest、validate_create_skill.py --require-change-records、增量扫描 | 逐项核验见 W15 回执 | checks/140/receipt-W15/result.md |

## Safety And Privacy

仅记录已有脱敏请求元数据，未保留请求正文或认证信息。使用离线 SDK、页面和许可历史替身。

## Risks And Follow-up

待独立复核。未执行全量 CI、真实浏览器、模型和业务验收。现有摘要不证明整套替换材料的外部真实性。

Refs: #117 / #140，checks/140/receipt-W15/result.md。
