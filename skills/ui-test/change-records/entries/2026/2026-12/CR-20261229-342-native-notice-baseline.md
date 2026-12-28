# CR-20261229-342 - 按原稿核对成功提示并区分已退场的旧节点

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff |
| Source | #117 v1.4 第 187、350、482 行，#199 复审，关联 #140 |
| Baseline | 2281a5621a35cb8d778c5a023108bad955246a97 |
| Author | Codex |
| Related Records | CR-20261229-341 |

## Summary

Midscene 创建和编辑使用原稿声明的成功提示比较方式。能证实旧提示已在本次动作前消失时，按新节点核对本次提示。

## Context And Problem

原生断言和即时采样允许按原稿包含匹配，查回投影却额外要求字面全等。采集时允许已消失的旧节点与新节点分离，投影却拒绝所有同文基线。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_projection.py | native_success_position | 保持实际读值与事件原文一致，按原比较器及完整文案核本次动作，复查基线。 |
| tests/test_reconciled_notice.py | 归因与重开 | 比较器、旧节点时序、重复提示及完整合成封存。 |
| references/interactive-exploration.md | 查回归因 | 明确旧节点可排除条件和文案边界。 |

## Decision And Alternatives

复用 case_results._matches、compatible_notice、interactive_native.native_items 和 native_results.receipt_history。对照 interactive_monitor.cjs 的采样与 observer/feedback.cjs 的隐藏、移除证据。仅凭包含成功字样或别处有消失记录不能确定归属。

## Detailed Change

在原生即时帧、当前值和独立查回均有依据时核验提示。比较器允许的标点差异仍须通过完整文案核验。检查原动作标记与调用时刻，旧节点的隐藏或移除均须早于对应时刻。新旧节点相同、基线仍在、缺时钟、同文重现、异框、语义不符或对象有歧义时不消审。

## Impact Analysis

沿用已交付旧版的完整重算及摘要匹配，不增加过渡版本兼容分支。原件、网络归属、写入额度、其他异常和正式 V5 均保持原行为。原回归文件已登记于 tests/isolated.json 的 execution 组。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | pytest test_reconciled_notice | 4 项复现，53 项通过 | Nwfix/red.log |
| 定向 | pytest test_reconciled_notice、test_readback_replay 和 test_native_interactive 相关项 | 372 项通过，124 项未选取 | Nwfix/reg.log |
| 封存 | 合成两步写入及独立查回，实际 _reconcile、seal 与 verify_sealed | 新旧封存重开成功，改动查回原件遭拒 | Nwfix/reg.log |
| 隔离登记 | tests/run_isolated.py 单文件执行 | 见隔离日志 | Nwfix/isolated.json |
| 包检查 | validate_create_skill.py 普通及 --require-change-records | 见本地校验日志 | Nwfix/base.log、records.log |
| 隐私 | 新增行检查 | 见本地日志 | Nwfix/scan.log |

## Safety And Privacy

只使用本地合成数据。测试代替页面、SDK 和原件，调用真实的投影与封存重开代码。未访问网站、模型、真实业务、其他检出或远端。

## Risks And Follow-up

本次覆盖交互投影和封存，未执行整套仓库、真实浏览器、PR、安装或对外发布。缺原始事件和双时钟证明的旧材料仍待审。

Refs: #199，#140，W014，N02。
