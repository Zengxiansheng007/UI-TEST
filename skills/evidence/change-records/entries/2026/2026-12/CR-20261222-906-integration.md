# CR-20261222-906 - 核对 Chrome 原生只读快照的零派发计数

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | evidence |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 v1.3、#160、#165 的本地三步只读回执 |
| Baseline | 70f84da |
| Author | Codex |

## Summary

核对 Chrome 原生只读快照的零派发计数，允许含两次只读观察和一次点击的真实尝试进入后续业务结果核验。

## Context And Problem

发布器汇总逐步派发数为 1。收证模块把两次快照也算入派发，错误累计为 3，在报告生成前抛出 E_STEP_MATERIAL_REQUIRED。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/__init__.py | chrome_case_attempted | 识别显式零派发的只读快照并核对归属 |
| tests/test_evidence_entry.py | test_chrome_native_read_is_attempted_without_dispatch | 混合步骤、只读、错配、未收到回复及旧格式 |

## Decision And Alternatives

仅调整原生只读分支。点击及其他操作继续独立计数，避免直接信任回执声称的派发总量。

## Detailed Change

原生 read + take_snapshot 明确记录整型零派发时核对语义定位与绑定页面。已完成观察须对应同页同次 Codex 原生快照，未收到回复的停点仍保留。旧格式缺少步骤计数时沿用原计数。

## Impact Analysis

报告、登记和证据索引沿用同一个尝试判据。是否尝试与业务是否通过分别判断。保留原生逐项结果校验、缺项处理及原始证据，不要求再次操作页面。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 回归 | python -B -X utf8 -m pytest -q skills/evidence/tests/test_evidence_entry.py | 修复前第 245 行失败，修复后 5 项通过 | checks/read-material/red.txt、green.txt |
| 原回执隔离副本 | build_batch、chrome_case_attempted、validate_case_results | 原生三步均保留，派发 0、1、0，归属与逐项结果通过 | checks/read-material/copy.txt |
| 候选检查 | validate_create_skill.py skills/evidence --require-change-records | 以本地校验输出为准 | checks/read-material/validate.txt |

## Safety And Privacy

增量扫描规则覆盖凭据、私有地址及本地路径，未发现匹配。原件保持只读，业务页面、模型、全局安装及远端均未操作。

## Risks And Follow-up

仅在副本验证投影和逐项结果。原件完整报告生成由集成候选统一重试，不重复页面动作。

Refs: #117, #160, #165
