# CR-20261227-753 - 核查后同步发布 Chrome 读值并保留即时提示的完整时序

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3、#140 运管端增补第 5、7 项、#170 双轴复审 |
| Baseline | 4a54e2574c4d23e9d1f0d1ce173ae71ad75f68db |
| Author | Codex |
| Related Records | CR-20261227-752 |

## Summary

Chrome 在本地内容、时序和页面检查后才登记原生值。即时回执采样只接受可归属的信号，保留其他提示的监测事实。

## Context And Problem

Chrome 先登记原生读值，后等待宿主并追加检查，期间中断会产生无法重开的记录。原生即时采样会被先到的无关组件抢占，也可能漏掉写后已消失的同文提示。重开时发现冲突已经太迟。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | checks | 暂存 Chrome 观察，同步发布原生值和检查。 |
| scripts/interactive_monitor.cjs | waitReceipt、sampleReceipt | 区分未归属杂音与匹配提示，核对本次写后历史。 |
| scripts/interactive_native.cjs | pairedRead | 纯只读 Chrome 只暂存原生快照标识与未核实缺口。复用冻结帧释放及重置操作。 |
| tests/interactive.test.cjs、tests/native_stop.test.cjs、tests/test_native_interactive.py | 离线对照 | 采样、原始事件、两种中断和停点重开。 |
| 仓库 tests/isolated.json、tests/test_isolated_runner.py | execution | 完整收录原生中断文件及选测断言。 |

## Decision And Alternatives

保持 Python 原件复核和历史重开判据。Midscene 已核分项及未核缺口有单独的进度契约，继续原样登记。Chrome 等待宿主核准整组。零动作只读步骤若已取得本页原生快照，先按既有取证契约保留快照标识、摘要和逐项未核实缺口。仅允许页面号和回执一致的版本 2 快照。未通过核查的值、业务原件及额外字段不发布。

## Detailed Change

原有采样时限不变。已绑定反馈以及普通截图仍沿用各自选取规则。未归属且文案不符的组件不结束原生匹配窗口。基线同文消失后可核新节点，写后先现后隐再现不再充当唯一新回执。

## Impact Analysis

未核实的写入保留未知，拦截后续依赖和重提。保留原始事件和禁错判定。原有格式及已封存记录不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 选测 | pytest test_isolated_runner.py | 修前 execution 缺文件，修后两项通过 | selection-red.log、selection-green.log |
| 事件 | node --test | 新增 7 项中修前失败 3 项，修后含既有场景 56 项通过 | history-red.log、history-green.log |
| Chrome | runInteractive | 修前中断 8 项失败，正常 4 项通过。修后见回执 | chrome-red.log、chrome-green.log |
| 重开及交付 | reconcile、finish、verify_sealed | 修前纯读缺步骤材料。修后 8 份 Chrome 中断及 1 份重复回执报告通过，后者另核 authorized | chrome-first.log、trace-reopen.log、pack-reopen.log |
| 候选和敏感信息 | validate_create_skill.py --require-change-records、扫描增量 | 见候选回执 | skill.log、scan.json |

## Safety And Privacy

使用本机合成数据，无业务页、凭据、模型、真实浏览器和外部服务。未发布或安装。

## Risks And Follow-up

受控检查不能证明真实工具、业务、权限或模型结果。独立复审及现场验收另记。

Refs: #117 / #140，checks/140/receipt-W12/result.md。
