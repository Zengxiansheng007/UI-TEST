# CR-20261227-172 - 隔离回归纳入同文档导航并逐项断言拒绝原因

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | validation |
| Scope | scripts-and-validation |
| Source | #171 入口回归漏选与错误信息复核 |
| Baseline | 1e7833f767daa6be905a66b5c041af406aebbde7 |
| Author | Codex |
| Related Records | CR-20261227-171 |

## Summary

隔离回归选择完整的导航用例文件。页面漂移、授权撤销和回执不匹配各自核对真实拒绝原因。

## Context And Problem

新增文件曾独立通过，仓库默认清单仍漏选该文件。12 项负向场景共用宽泛匹配，错误原因变化仍可能误报为通过。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/interactive_navigation.test.cjs | 反例 | 逐项匹配完整错误消息，保留原动作次数和快照断言。 |
| 仓库 tests/isolated.json | execution | 登记导航文件一次。 |
| 仓库 tests/test_isolated_runner.py | test_checked_selection | 与同类入口一起按完整路径防漏。 |

## Decision And Alternatives

沿用隔离运行器的执行组和已有防遗漏检查，无新增运行模式。根据实测回执和对应产品分支区分 PAGE、DENIED 和 ASSERTION。

## Detailed Change

12 项共用反例中 10 项要求页面拒绝。撤销许可要求 DENIED，错误回执要求 ASSERTION。文件内其他单一错误码也改为完整消息匹配。

## Impact Analysis

仅覆盖 #171 本轮导航修复。未改业务执行器、授权机制或旧测试证据。

## Validation Evidence

证据目录为 checks/171/fix-v7/selection。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 清单 | pytest tests/test_isolated_runner.py::test_checked_selection | 未登记时明确报出导航完整路径 | red-selection.log |
| 拒绝原因 | 同一组内存场景单独记录实际错误 | 10 个页面拒绝、一个授权拒绝、一个回执拒绝 | codes.log |
| 受控反例 | 授权撤销换成文档变化 | 原匹配接受错码，修订后拒绝 | old-accepted-wrong-code.log、new-rejected-wrong-code.log |
| 逐文件 | tests/run_isolated.py 的 run 函数 | 执行组导航与运行器自测分别记录 | execution-green.json、runner-green.json |
| Skill | validate_create_skill.py --require-change-records | 单独核对 | skill.log |

## Safety And Privacy

仅使用隔离目录和合成测试。未使用现场账号、真实页面或外部模型。新增行敏感项检查见 scan.json。

## Risks And Follow-up

全量隔离联跑由集成候选统一执行。此次不表示已在远端 PR 执行或已获得宿主提升资格。原基线未提供 gate-contract.json。

Refs: #117, #171, CR-20261227-171
