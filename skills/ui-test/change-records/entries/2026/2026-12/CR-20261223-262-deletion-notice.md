# CR-20261223-262 - 独立查回后只将本次删除成功提示记为附注

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | UI-TEST #117 v1.3，#161 与 #162，C162A 原件 |
| Baseline | 0b7f947227d93546c5e48d5c83b809ae4df5e4e6 |
| Author | Codex |

## Summary

独立查回后只将本次删除成功提示记为附注。仅修改交互式原生删除复算。

## Context And Problem

正常网页反馈的判定曾依赖唯一发现、可归属流量、截图和受理回执。C162A 已经明确删除同一对象且同名对照仍在，接口受理未知，成功提示却额外进入人工复核。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_projection.py | project, reconcile_readback, confirm_deletion_notice | 通过独立查回后按原始事件逐条判别 |
| tests/test_readback_replay.py | native_deletion 和两组参数化测试 | 两个核验方的 26 个成功及反例输入 |

## Decision And Alternatives

复用删除证据核验和事件索引。不按成功文案批量解除待审，不推断接口结果，不增加浏览器动作、截图要求或网络调用。

## Detailed Change

沿用目标与动作、成功提示、原标题及改名重查和对照对象核验。全部核实后，对应原生核验方的成功事件须在动作之后可见，原始时刻及文案与本次见证一致。旧节点同文提示、归属其他操作和歧义匹配留待核对。只调整投影中对应的一条发现，保留同屏错误和部分采集状态。

## Impact Analysis

Chrome 和 Midscene 使用同一个交互复算入口。只有满足条件的提示不再形成待审项。接口受理仍由原始凭据决定。原始未知写入、授权、重试、凭据使用及其他动作规则均保持不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 现场留存证据 | 对本地合成页 C162A 运行原件只读复算，并独立生成复核统计 | 删除已确认，接口未知，待审 1 → 0。105 份原件哈希不变 | checks/162/review-c162a 下 baseline、final 和 review.log |
| 两路线离线回归 | pytest 运行 test_readback_replay.py 和 test_native_interactive.py | 8 个误报与 2 个旧提示反例先复现，修复后 94 项通过 | checks/162/review-c162a 下 red.log、red-old.log、green.log |
| 独立运行检查 | 保留证据与同屏异常用例 | 两项均通过 | checks/162/review-c162a/runtime2/result.json |

## Safety And Privacy

仅使用本地合成页的已留存证据与受控测试输入。未发请求，未调用浏览器或模型，未修改旧报告或登记。

## Risks And Follow-up

复算结果无权回写原批次。Midscene 此次使用离线输入。候选版本的前向验收和发布另行办理。

Refs: #117, #161, #162
