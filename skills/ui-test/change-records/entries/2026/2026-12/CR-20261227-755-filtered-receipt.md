# CR-20261227-755 - 在提示文字隔离前核对归属并保留接续创建的核验记录

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3 第 120、162–165、176、226 行，#140 运管增补第 5、7 项及 W13 双轴复审 |
| Baseline | 2c4a6ea84494b763f35412d17860752c7bc53aa9 |
| Author | Codex |
| Related Records | CR-20261227-754 |

## Summary

在提示文字隔离前核对归属并保留接续创建的核验记录。冲突不会确认写入或使已完成的写后核验成为新的可用身份。

## Context And Problem

监测收尾替换页面文案后，同文再现可能失去关联，不同文案也可能变成同文。接续第二次创建时，封窗前已核的第三段记录和封窗后未知的最终结论可能同时存在。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs | finish | 文字隔离前核对同文关系。 |
| scripts/interactive.cjs、scripts/interactive_native.cjs | closeReceipt、settleWrite | 冲突保留原结论、停点及单次登记。 |
| scripts/ui_test_core/native_results.py | receipt_history | 先复核关联位置，再重放完整提示历史。 |
| scripts/ui_test_core/interactive_projection.py | resume_effect | 分开验证写后核验与最终写入结果。 |
| references/interactive-exploration.md | 即时提示 | 明确关联和接续边界。 |
| tests/interactive.test.cjs、tests/native_stop.test.cjs、tests/test_native_interactive.py | 合成收尾 | 回调、隔离、停点、写后降级及损坏对照。 |

## Decision And Alternatives

复用原生回执、单次登记和既有监测窗口。对替换提示只增加同文关系和位置核对，无原文副本或文字摘要。沿用既有删除查回和旧记录核验，不补推历史隐藏内容。

## Detailed Change

未转换的提示仍按原值比较，转换后的占位不参与字面比较。原有监测缺口不构成业务失败。封窗后唯一归属受损时继续保留其他独立断言，保留未知与停点。接续创建须按同一动作、对象、时序、许可余量和已完成自然请求验证写后凭证。

## Impact Analysis

只影响交互式即时回执及接续创建复核，无额外查询、授权、派发或历史迁移。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原问题 | node --test | 无回调和文字替换漏判，映射到同文误判 | red-absent.log、red-replace.log、red-alias.log |
| 发布重开 | pytest test_native_interactive.py | 修复前有效冲突被拒或损坏关联漏检 | red-reopen.log、red-reopen-2.log |
| 定向回归 | Node、pytest、validate_create_skill.py --require-change-records、增量扫描 | 逐项结果见 W14 回执 | checks/140/receipt-W14/result.md |

## Safety And Privacy

本地合成事件、同页替身与测试用回执。未操作浏览器、业务、账户、手机、模型、全局或远端。

## Risks And Follow-up

候选待独立复核。未跑全套 CI 和真实宿主。原件关联一致性检查不证明真实业务发生。

Refs: #117 / #140，checks/140/receipt-W14/result.md。
