# CR-20261219-006 - 核实定位取消后仅履行原创建名额一次

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | #117 v1.1，故事 11、12、43、52 和 N36 |
| Baseline | attempt_binding.cjs SHA-256 c0dbc36afa27feec9ea3548b6c894e95932fb28c9271ce3fe4397349a5ceaaf6 |
| Author | Codex |
| Related Records | CR-20261219-004、CR-20261219-005 |

## Summary

已占用创建名额的定位动作在派发前被取消时，只有原授权、SDK 取消轨迹、模型失败链、零业务流量和独立读回全部成立，才允许同一对象在同一任务内履行一次。原始未知记录和两个层级的写入占用始终保留。

## Context And Problem

尝试登记早于模型定位。定位失败会留下原占用和未知结果，不能据此推断业务动作已经执行，也不能只凭未见成功回执就重新提交。此前接续检查只识别首个已受理创建，没有区分可证明未派发的唯一取消动作。原创建的写前状态也需要和账号、标题一起核验。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/attempt_binding.cjs | reserve、start、claimEffect、verifyResumeCreate | 原始两次派发、任务账本及独立查回核对，排他履行证明 |
| tests/serial_attempt.test.cjs | cancelledFixture、resumeFixture | 追加取消前提、历史原件变化和重复履行反例 |

## Decision And Alternatives

不删除原 claim，不恢复旧额度，不改变旧结论。仅在显式 resume_cancelled 关联原派发和完整标题时对该单项检查独立见证。用排他新建保存履行证明，另在任务账本登记其摘要。任一写入中断或存在既有冲突均不得重试。

## Detailed Change

接续保留原任务、用户指令、步骤、顺序、意图、权限及写入目标。核验最初已受理的创建、后续停止的批次及二者封存，绑定逐步摘要、SDK 对应原件、原视口图文、唯一请求及失败顺序。仅接受独立定位失败且 Tap 取消、无命中及执行时间，同时业务流量、监测流量和迟到响应均为空。逐项查回同页、同标题和默认其余筛选条件下的完整空结果和既有对象唯一记录，绑定两张原图、查询文件与宿主记录。登记、重入、启动和写入继续核验原件。追加见证不构成页面回执。

## Impact Analysis

仅适用于指定串行交互批次的直接接续，不开放多轮重新申请。普通模型失败、业务派发不明、有业务请求或只缺回执的情况保持停止。已受理创建补核写前可用状态。已批准的后续独立写入继续使用既有登记逻辑。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Red | node --test --test-name-pattern="cancelled locator can fulfill\|a claim or dispatched" tests/serial_attempt.test.cjs | 0/2 | resume-cancelled/red.txt |
| Red | 监测到请求而写入记录为空 | 0/1 | resume-cancelled/red-signals.txt |
| Delivery | 原履行与后续写入后回查同版输入，拒绝重启 | 先复现再核验 | resume-cancelled/red-publish.txt、resume-cancelled/green-publish.txt |
| Offline | node --test tests/serial_attempt.test.cjs | 见离线记录 | resume-cancelled/all-green.txt |
| Forward | 实际输入投影，隔离内存登记 | 见预核记录 | resume-cancelled/preview-input-r8.json |
| Package | validate_create_skill.py --require-change-records | 见校验记录 | resume-cancelled/package-records.txt |

## Safety And Privacy

合成测试只使用本地临时目录。预核只读现有材料，登记输出仅存在隔离内存；不接触登录凭据，不发起真实请求，不修改历史或冻结包。未知用量、实际服务和业务原结果保留。

## Risks And Follow-up

同版登记回执在交付封存时仍可复查，已履行后启动和再次领取均拒绝。独立读回须由调用者提供核准的原件摘要。调用者继续负责当时有效的许可、同页最新状态和业务写前检查。传输故障本身不能证明业务未派发，其他取消状态不适用。未进行真实业务续行、全局安装或宿主晋级。

Refs: [index](../../../index.md) · [尝试登记](../../../../references/first-consent.md)
