# CR-20261223-871 - 区分错误否定范围与跨帧资源归属

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 #164，W020、W028 与独立反证探针 |
| Baseline | 0da93a4c |
| Author | Codex |
| Related Records | CR-20261223-870 |

## Summary

区分错误否定范围与跨帧资源归属。

## Context And Problem

全句查找否定词掩盖了权限或网络原因之外的明确失败。窗口结束时单帧不能排除期间出现过其他帧。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs | 提示判据与归属 | 区分错误否定范围与跨帧资源归属 |
| scripts/ui_test_core/interactive_projection.py | 提示判据与归属 | 区分错误否定范围与跨帧资源归属 |
| scripts/observer/technical.cjs | 提示判据与归属 | 区分错误否定范围与跨帧资源归属 |
| tests/test_native_interactive.py | 提示判据与归属 | 区分错误否定范围与跨帧资源归属 |
| tests/resource_failure.test.cjs | 提示判据与归属 | 区分错误否定范围与跨帧资源归属 |

## Decision And Alternatives

沿用原生提示、监测帧和已有请求索引。仅凭提示角色、否定词出现或结束时帧数不能确认业务结果与故障归属。

## Detailed Change

按分句核对否定对象，原因中的否定不抵消已明确发生的失败。采集和独立复核按同一规则处理。窗口曾有多帧、子帧进出或其他帧请求时不合并资源错误。

## Impact Analysis

明确禁错时识别已发生的新错误。其它不明提示和跨帧信号保留待审。原始证据和写入限制保持不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 禁错分句 | pytest test_native_interactive.py | 双端 2 例复现，修复后 9 项通过 | checks/164/implementation/r3-red-notices2.log、r3-final-notices.log |
| 独立反例 | 受控 notices.py | 5 例明确失败，1 例否定待审 | checks/164/implementation/r3-final-qa.log |
| 技术归属 | node --test | 46 项通过，跨帧反例三组仍待审 | checks/164/implementation/r3-final-node.log、frame-red.log、frame-green.log、frame-probe.log |
| 变更记录 | validate_create_skill.py --require-change-records | 见校验日志 | checks/164/implementation/r3-strict.log |

## Safety And Privacy

不增加浏览器或模型操作，不导出资源网址或敏感文案。参见 checks/164/implementation/r3-scan.log。

## Risks And Follow-up

仅识别可归属、语义明确的新提示。受控样本不能代替独立双路线验收，未更新全局安装。
