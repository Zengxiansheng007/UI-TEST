# CR-20261222-881 - 按原生业务事实核实受理及预期拒绝

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation, safety-and-governance, references-and-assets, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 · #160、#162 写入评审 |
| Baseline | 70f84da2f25395025af11898efb5ea92af5f2df7 |
| Author | Codex |

## Summary

按原生业务事实核实受理及预期拒绝

## Context And Problem

任意含对象的提示可能被误认为计划写入结果。原生写入缺少自然响应观察且标准监听下发布失败。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/semantic.cjs, scripts/native_effects.json, scripts/chrome_step.cjs, scripts/publish.py, tests/test_native_effects.py, tests/write_sample.cjs, tests/technical_sample.cjs, tests/test_technical.py, references/p0-runtime.md | 探索交付 | 按原生业务事实核实受理及预期拒绝 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

只认本次写入对象和明确结果层级。拒绝还要在同一行对比独立业务状态。可归属矛盾限一次获准只读核实，保留原观察及接口信息。发布端重算。技术样本从采集起使用发布时的运行号、用例及分支，增加错归属拒绝对照。未识别文案及缺未生效证明停止依赖项，禁止重提。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | test_native_effects.py、Chrome 技术/语义与原生输入回归、Node 串行测试、validate_create_skill.py --require-change-records | 新增 19 项和 Node 65 项通过，两包校验无发现。Python 扩展共 83 项，67 通过，16 项既有失败均由 70f84da 复现，见 baseline.log。统一采集和发布身份后技术用例 15 项通过，见 fixture.log。2 项旧许可交主线核实 | 117v13/checks/effects/ 下 red-base.log、red-kind.log、pysuite.log、nodesuite.log 及包校验日志，仅离线合成样本 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。增量敏感字段扫描未发现凭据。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #160, #162
