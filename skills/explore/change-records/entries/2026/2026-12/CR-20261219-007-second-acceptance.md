# CR-20261219-007 - 第二次创建受理后按原计划接续

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | #117 v1.1，故事 11、12、43、52 和 N36 |
| Baseline | attempt_binding.cjs SHA-256 b7b4351186699bc2775682a3d2e35353be19942b78021adbcaf1a733e8a99fa8，serial_attempt.test.cjs SHA-256 267cc9fe50fcde047e96f6502341b328bb9afeb1402be47b6199483e616dc1bb |
| Author | Codex |
| Related Records | CR-20261219-004、CR-20261219-006 |

## Summary

串行交互任务第二个对象的创建已经受理，后续只读步骤在派发前停止。新增 resume_second，在直接接续中核对两个已受理对象和中间取消的原件，移除第二次创建及其准备，保留其余原步骤及写入范围。

## Context And Problem

原有接续只识别首个受理和未派发的定位取消。第二个对象已使用原创建名额时，旧逻辑要求首个创建来自紧邻的上一次运行，因而拒绝合法接续。清除历史占用或重新申请创建都会失去防重依据。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/attempt_binding.cjs | reviewedChanges、checkSecond、secondReceipt、checkCancelled、claimEffect | 串联三批原件与剩余写入的归属，登记、重入、启动和写入时核对 |
| tests/serial_attempt.test.cjs | secondFixture、second acceptance | 合成受理、取消、编辑及交付，覆盖时序、权限、伪造与重复 |

## Decision And Alternatives

保留原任务和项目两层写入占用、取消记录及唯一履行凭证。第一项继续由 verifyResumeCreate 返回，第二项只从已核验的 scope.resume_second 取得。接续没有创建权限，也不恢复已消耗的请求或写入次数。

## Detailed Change

只接受紧邻的、含首个受理和取消引用的已封存串行批次。复核原创建、定位取消和独立查回，核对第二次创建的唯一履行、模型定位、SDK 点击、自然请求、独立写前及写后读值和同页停点。后续回查按派发标识区分原始占用、履行及新批次已执行的剩余写入。按原计划来源定位同一用例中连续的创建准备项。保留此前读项及后续所有步骤、顺序、意图和权限，变更技术文件仍须独立复核。

## Impact Analysis

仅覆盖已核实的单次定位成功、单次受理和后续未派发只读停点。执行结果不明、授权变化、其他停点、批次不相邻或原件缺失仍停止。历史记录原样保存。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Fixture | 首轮测试夹具误从意图读取权限，已改为读取已登记决策 | 保留失败 | chain9/red.txt |
| Red | 原校验器接收合成的第二个受理 | E_RESUME_CREATE | chain9/red-contract.txt |
| Green | 接续后编辑、复核及防重 | 1/1 | chain9/first-green.txt |
| Forward | 只读核对三批原件，内存投影 | 保留 24 步和 3 项后续写入 | chain9/preview1.json |
| Offline | node --test tests/serial_attempt.test.cjs | 见回归记录 | chain9/all-green.txt |
| Package | validate_create_skill.py --require-change-records | 见本地记录 | chain9/package-records.txt |

## Safety And Privacy

单测使用临时合成样本。现场复核只读本地原件，不向真实任务登记、不发起业务或模型调用，不把业务对象的实际标题、账号、截图或请求内容写入 Skill。

## Risks And Follow-up

接续仍依赖调用入口核实当时有效的授权、页面当前状态和具体对象。此记录只覆盖本地候选实现，未运行真实接续、安装或取得宿主验收。

Refs: [index](../../../index.md) · [尝试登记](../../../../references/first-consent.md)
