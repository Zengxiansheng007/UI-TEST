# CR-20261219-725 - 按许可占用和命中时刻核对接续写入

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.1 T30、T31，接续写入原件的离线核对 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a 及 CR-20261219-724 所在本地候选 |
| Author | Codex |
| Related Records | CR-20261219-724 |

## Summary

封存时逐次核对同一写入的许可占用前检查、命中检查和创建回执。两次创建均已受理时，删除第二个对象必须核对其独立的原始标识。

## Context And Problem

常规交互在占用许可前及点击前各核对一次。后一次的可用许可已减少。原投影器逆序取最后一次写前证明，却用占用前的许可和时间窗检查，拒绝了已受理的真实记录。历史合成样本缺少命中阶段，未能发现该错误。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_projection.py | guard_fields、resume_effect | 区分占用、命中与创建后证明，绑定已受理对象 |
| tests/test_interactive_publish.py | 接续投影和综合封存 | 还原双阶段余量、时间和字段，并验证双对象来源与剩余写入 |

## Decision And Alternatives

复用 interactive.cjs 和 effect_guard.cjs 产出的事实，沿用 SDK 原件中的定位结束与操作开始时刻。只改用第一条证明会漏检点击前的对象变化。

## Detailed Change

同一写入的第一次证明必须在监测开始至许可占用之间，剩余清单从当前写入开始。成功派发或命中已获批时，第二次证明必须位于定位完成至实际操作开始之间，清单移除当前写入。每次同时核对快照与各字段时间、权限引用、对象、账号、状态及删除身份。停在命中前的未知写入允许仅保留占用前证明，仍保留未知结论。

对账后本轮受理的创建继续使用其创建后同页标识。若两份创建回执均来自已经核实的先前运行，按各自对象、原始标题及标识核对。第二份已受理来源与未派发接续互斥。

## Impact Analysis

只影响带接续来源的交互封存。沿用原始许可、占用账本、同页查证和自然请求检查。未改动实际派发、运行登记或历史原件。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原记录只读核对 | midscene 和 verify_write | 修前 E_INTERACTIVE_RESUME_EFFECT，修后通过 | 输入的六份原件摘要保持不变 |
| 定向反例 | test_resume_second_delete_guards 及双阶段受理样本 | 修前 19 项失败，2 项通过 | 覆盖重复、漏项、乱序、伪造及越界 |
| 离线封存 | pytest test_interactive_publish.py -k "resume_second_delete_guards or resume_create_seal" | 44 项通过 | 双方删除身份错配被拒，只保留本轮剩余写入 |

## Safety And Privacy

测试使用合成数据，真实原件只读核查的证据保留在获准位置。未请求模型、重试业务写入或发布真实报告。

## Risks And Follow-up

独立授权链校验由入口负责。单步只读回放仅证明该写入的投影检查通过，整个批次能否交付需由标准流程另行验证。

Refs: #117，CR-20261219-724
