# CR-20261213-412 - 限定 Chrome 异常历史裁决的跨批引用

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | experience |
| Change Type | changed |
| Scope | core-skill-md, scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #114 T12，REQ-003、008、009，N14、N15、N18 |
| Baseline | f8cdb18 |
| Author | Codex |
| Related Records | CR-20261213-411 |

## Summary

用户明确要求记住时登记单个发生项。后续批次核对来源和实际影响后只读返回判断依据。

## Context And Problem

原查询无法区分普通复核与明确记住的请求，也没有检查来源答复是否被替代。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | Chrome 探索 | 明确用户意图、来源和使用边界 |
| references/anomaly-experience.md | 登记及查询 | 调用参数与返回依据 |
| scripts/__init__.py | query 和 remember_anomaly | 保留现有经验分支，单独接入异常引用 |
| scripts/anomaly_experience.py | 范围核验 | 限定发生项、时间、用户答复、项目和当前实际影响 |
| tests/test_anomaly_experience.py | 离线回归 | 同套件交付、复核、记住、查回与反例 |

## Decision And Alternatives

复用项目文件和同套件 review、experience、execution-report。与自动策略隔离，不新增 SQLite 权威或自动复核路径。

## Detailed Change

项目内目录保存每次明确请求与来源、条件和记录时间。重读检查答复摘要、原件、当前发生项、业务结果和时序。对不匹配、冲突和失效分别返回依据。

## Impact Analysis

原查询参数继续可用。仅项目经验登记需要写入文件，阶段报告、历史答复、运行计数和下游授权保持不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 离线测试 | python -B -m pytest skills/experience/tests | 基础六项、补充两项通过 | t12/green3.log，t12/green4.log |
| 结构 | validate_create_skill.py skills/experience --require-change-records | P0、P1、P2 均为零 | t12/validate.log |
| 敏感信息 | 新增文件与脚本按凭据模式检查 | 十二项文件链接、格式与凭据模式检查通过 | t12/scope.log |

## Safety And Privacy

仅使用脱敏标签与指纹。只读查询没有业务动作。未执行安装、远端发布、真实业务、外部模型或宿主提升。

## Risks And Follow-up

独立窗口和真实复现由主验收另行核实。版本和授权由用户确认，项目文件的完整性检查不证明用户身份。

Refs: UI-TEST #114 T12，CR-20261213-411。
