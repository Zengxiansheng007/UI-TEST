# CR-20261219-004 - 核验已受理的创建并从只读停点接续

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | #117 v1.1，故事 11、12、43 |
| Baseline | attempt_binding.cjs SHA-256 f46de4c2564f7670f0f7b185cfc0cb4aced49ec59ee46384b348666d4781a135 |
| Author | Codex |
| Related Records | CR-20261219-001 |

## Summary

已受理的唯一创建由原始记录证明。在同任务修复定位时，只执行登录及通用前置和只读停点起的未完成步骤。

## Context And Problem

原有修复核对要求全部步骤、顺序及写入不变。原创建已经占用任务与项目写入，原样重跑会命中写入保护，移除已完成步骤则因范围不一致被拒绝。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/attempt_binding.cjs | reserve、start、verifyResumeCreate | 登记、重入和启动核验，导出供调用者再次核验的同步函数 |
| tests/serial_attempt.test.cjs | resumeFixture | 合成本地原始批次和接续，独立验证成功、篡改及缺失 |

## Decision And Alternatives

保留原来的写入占用和修复审查。单独允许 scope.resume_create 指定原运行、派发、步骤、写入、对象、完整标题、页面账号和首次发布时间。重新授权原创建会带来重复提交风险，直接采用外部给出的成功状态无法证明原动作已受理。

## Detailed Change

先查原任务账本、派发封存、计划和逐步摘要，再核对唯一创建的执行器回执、请求受理、写前对象及账号和写后对象及时间。接续要求 repair_review 和独立 input_directory，保留原有动作、意图及各步决定，仅移除已用的首个创建和已经完成的正文。逐次核验允许本次派发按序占用后续写入。其他尝试、同名替代对象或未知结果不满足条件。

## Impact Analysis

单例、关联调用、非交互和未声明接续的原计划沿用既有流程。调用者继续负责有效授权、页面现状、模型许可和实时写前保护。核对历史结果不会建立新的业务成果。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Red | node --test tests/serial_attempt.test.cjs | reproduced | 同任务子集被 E_ATTEMPT_INPUT 拒绝，追加失败读值反例揭示只检查动作返回的缺口 |
| Offline | node --test tests/serial_attempt.test.cjs | see validation record | resume-bind/guards-green.txt |
| Package | validate_create_skill.py --require-change-records | see validation record | resume-bind/package-records.txt |

## Safety And Privacy

仅使用合成测试和现场既有原件的本地只读核对。测试不连接业务页面，不读取登录凭据，不调用模型。包中不存放实际标题、账号、地址或原始图像。

## Risks And Follow-up

仅覆盖从单次已受理创建直接接续的场景。未提供多次接续、跨任务迁移或未知写入重试。实际业务执行、宿主审查、安装和发布另行验证。

Refs: [index](../../../index.md) · [尝试登记](../../../../references/first-consent.md)
