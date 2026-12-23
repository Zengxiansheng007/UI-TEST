# Web 隔离检查

在仓库根目录用 Python 3.11、Node.js 24 和[测试依赖](../../tests/isolated-requirements.txt)。两种运行时都要能从 PATH 找到。在独立的 Python 环境中可用 `python -m pip install -r tests/isolated-requirements.txt` 准备依赖。检查本身不安装软件，无须浏览器、业务账号或模型。

```sh
python tests/run_isolated.py
```

正式预算样例按调度时登记的进程号核验执行者。Windows 上部分虚拟环境的 python.exe 会另起解释器进程，导致登记号与实际 pytest 进程号不同，返回 `E_CODEX_PROCESS_NOT_DISPATCHED`。请使用可直接启动的 Python 3.11 解释器和对应依赖，保留进程身份检查。

[拉取请求工作流](../../.github/workflows/web-isolated.yml) 使用相同命令。发布前分别保留本地和实际 PR 的完整 JSON、进程退出码、运行链接与候选提交。对照以下各项。

- `candidate`、`candidate_after` 给出开始和结束时的 Git 提交、树和工作区清洁状态。两次不一致时命令失败。无 Git 元数据或读取失败时为 `null`。只有两次清洁且版本可核实的检出可用作干净候选。实际 PR 若检出合并提交，单列与本地提交的差异，核对最终树。
- `manifest_sha256` 绑定[清单](../../tests/isolated.json)原始字节。逐组、逐文件核对场景名、通过、失败、跳过及退出状态，检查总计和顶层 `exit` 是否符合实际进程退出码。标明每项差异，变更后复核受影响范围。缺少实际 PR 回执时只记发布待验。
- 每个 pytest 文件使用本次随机空目录里的独占子目录作为 `--basetemp`，结束后清理。失败诊断只保留结果、日志和已有的 JUnit XML。若宿主临时目录过长，给本次进程的 `TMP`、`TEMP`、`TMPDIR` 指定仓库外较短的独立可写目录。使用磁盘上的实际大小写，避免子进程返回不同的路径拼写。保留路径预算和失败记录。

## 检查范围

从所选套件的 [ui-test 主流程](../../skills/ui-test/references/selected-workflow.md)、[Midscene](../../skills/explore/references/exploration-delivery.md) 或 [Chrome](../../skills/explore-chrome/references/p0-runtime.md) 的 Special exploration paths 查找动态目标、交互式与关联用例。先核实实际监测、授权和写入保护能力，再选入口。测试不访问业务页面。模型、MCP、页面、网页事件和审阅回执使用合成替身，模型出口仅与本机回环接收器交换合成数据，所选套件的执行、发布、判定与读取代码实际运行。

| 组 | 正常和错误对照 |
| --- | --- |
| execution | 核实三处导航及逐轮默认、显式 Chrome、恢复默认。计划与交互入口核原动作、必要断言与双通道，按用例要求检查回读。交互时换页、目标歧义不得派发，事后补写不能证明自动监测。 |
| observation | 已监测零事件与缺通道分开。原预期禁止报错时，漏配或人工声明不算通过。保留自然回执冲突、取消和迟到归因。 |
| report | 关联时间线从调用方到被调用方再返回。核对错序、冲突、缺失的原会话、双检版本与换图重验。 |
| screenshots | 核对原图、归属、摘要、查看链接与截取范围。过窄图、邻步替代和断链不能补齐证据。 |
| linked | 同一对象只接续一次。核对调用前后顺序、动作数、权限变化、写入未知与中断恢复。 |
| cross-route | 两种来源乘两种消费路线。核对原生断言、缺失的必验和独立 P1 入口。可复用已证实的终态，不能据此证明全程无错。全覆盖时业务动作、新运行和新报告均为零。 |
| preservation | 检查首版计划及尝试身份、写后核实、双路线登记、正式 V5 和归档恢复。旧版、内容损坏及身份不符不能误配。 |

[双路线报告对照](../../tests/test_route_observations.py)用合成动作及断言原件逐路生成 HTML，再从运行登记查回四项结论。覆盖正常、值不符、只有工具回执、辅助图缺失和唯一必验图缺失。分别删除一路、把辅助缺图改判失败、把工具回执改判通过，检查能否定位场景、路线、用例和步骤。此处只验证可重复的判定和交付，不证明真实执行者资格。另按 W013–W032 记录同候选原件、两路实际观察与差异，区分真实执行、受控故障和仓库回归。

[主入口预约](../../skills/ui-test/tests/test_interactive.py)与[同页核验和写入保护](../../skills/ui-test/tests/interactive.test.cjs)覆盖[受控交互流程](../../skills/ui-test/references/interactive-exploration.md)。分别在 [Midscene](../../skills/explore/tests/interactive.test.cjs) 和 [Chrome](../../skills/explore-chrome/tests/interactive_actor.test.cjs) 检查实际适配器对合成执行回执的处理，再由[发布回归](../../skills/ui-test/tests/test_interactive_publish.py)核对两条路线的动作归属、原步骤和登记。清单按包内完整路径区分同名文件。

[选择方式配对](../../tests/test_entry_parity.py)对 Chrome 的同一业务回读和闪现提示分别走标准、交互式入口。Midscene 对相同目标分别注入无提示、300 毫秒提示和反馈观察不可用。检查独立动作记录、监听状态、原步骤回执与报告统计。300 毫秒为合成事件时刻差，不表示检测上限。无触发、无覆盖、已覆盖却漏检、无事却误报和错归属需要分别检查。没有事件记录不能直接推出未发生异常。

## 授权、原件与复核

先沿上述导航定位实际入口，再按[清单](../../tests/isolated.json)中的完整路径定位场景。主流程与独立启动读取同一任务的授权记录。核对用户指令、需回应的问题、允许的组合和真正发生的动作。查看与自动检查不计入业务追问。宿主审批、系统权限、验证码协助与异常裁决分列。相同问题跨运行、重入和入口只按任务计一次。

| 隔离样本 | 正常与反向核对 |
| --- | --- |
| [首次与项目授权](../../skills/ui-test/tests/test_first_consent.py) | 首次缺接收人、视口，合并一次。新增账号、收件人与服务同样一次。已有许可复用为零。附件、未答项、撤销、不同主体和副本不得放行。模拟设备及用户变化。 |
| [更换运行包](../../skills/ui-test/tests/test_attempt_binding.py)、[关联恢复](../../skills/explore/tests/linked_stage.test.cjs) | 同范围修复与独立新任务不重问。换接收人、脚本错版、结果未知和已用动作不允许重发。 |
| [出口与限额](../../skills/explore/tests/model_destination.test.cjs)、[可见范围](../../skills/explore/tests/model_viewport.test.cjs) | 本机回环接收器实收合成载荷。通过已批主备切换，第十次失败后无第十一次。不明页面、隐藏文字或撤销后停止。 |
| [已聚焦输入框的回车](../../skills/explore/tests/local_enter.test.cjs)、[关联对象名称和编号](../../skills/ui-test/tests/interactive_name_id.test.cjs) | 验证仅取一次当前页的本地画面，不创建模型客户端。认证页面和错位焦点拒绝。核实同一单元格内完整名称和编号，近似名称、多行或多匹配不放行。 |
| [双路线与 P1](../../tests/p1_consistency.test.cjs) | 原范围补读不重问，已覆盖不新跑，两个新目标只提一次并逐项决定。Chrome 与正式执行保留各自授权。 |
| [探索交接](../../skills/ui-test/tests/test_standard_originals.py)、[正式采集](../../tests/test_offline_originals.py)、[预算与 V5](../../skills/playwright-run/tests/test_formal_budget.py) | 同项目保留业务原值和整页采集参数。异项目、凭据隔离不明或文本有秘密时不存图。正式模拟断言失败和写入未知分别对照 V5 与停点。 |
| [业务](../../skills/execution-report/tests/test_business_review.py)、[外观](../../skills/execution-report/tests/test_appearance_review.py)及[同版双检](../../skills/execution-report/tests/test_dual_review.py) | 比对日常与离线的图文归属。错图、改文、缺证及意见分歧保留。 |

这些检查使用独立进程与合成指令。跨日新对话、物理设备隔离、真实模型传输、[浏览器像素](../../skills/ui-test/tests/test_formal_originals.py)和两人实际独立审阅另取证。

## 结果和复查

每个文件在独立进程串行运行。单文件时限由每行的 `timeout_seconds` 标明，当前为 2,400 秒。超时标为 `error: TimeoutExpired`，无正常退出时 `exit` 为 null。整个 PR 作业另有 120 分钟时限。若外层中止而无完整摘要，保留已知停点，未取得结果的文件不能计入通过。JSON 的 `group`、`file`、`successes`、`failures`、`skipped` 及 `exit` 定位场景。`error` 表示进程或结果读取异常，`not_run` 说明未运行范围。跳过、失败或空运行返回非零。详细断言与临时 JUnit XML 不上传。命令自测在临时目录中制造和还原 Node 与 Python 断言失败，检查进程退码及脱敏结果。

需要留存首次失败断言时，在本地运行前把 `UI_TEST_ISOLATED_FAILURES` 设为仓库外受限目录下的全新子目录，仍执行同一命令。例如在 PowerShell 中运行以下命令，完成后清除此变量。

```powershell
$env:UI_TEST_ISOLATED_FAILURES = Join-Path $env:TEMP ("web-isolated-" + [guid]::NewGuid())
try { python tests/run_isolated.py } finally { Remove-Item Env:UI_TEST_ISOLATED_FAILURES }
```

按摘要 `results` 从 1 开始的序号查找对应子目录。只对失败或运行异常的文件保留该行 `result.json`、进程输出 `output.log` 和已生成的 `tests.xml`。进程异常时 XML 可能缺失或不完整。目录内可能含本机路径和断言原文，仅限本地复查，不提交或上传。目标已存在、位于仓库内或无法创建时，命令在执行前返回 2。未设置变量或存在 `CI`、`GITHUB_ACTIONS` 时不保留这些文件。公开摘要和通过条件保持一致。

需要复查时，在相同提交的干净副本直接对目标文件运行 `node --test <文件>` 或按[入口](../../tests/run_isolated.py)里的导入设置运行 `python -m pytest <文件>`，不要用筛选结果代替统一命令。隔离样本只能证明清单内的行为。全仓、真实模型、官方 MCP 操作、实际业务效果和独立审阅均需另行核实。

扩展执行入口时同步核对三处场景导航和[配对测试](../../tests/test_entry_parity.py)，把可重复的离线正反对照加入对应组。Node 文件使用 `.test.cjs`，Python 文件使用 pytest。使用公开的合成场景名和参数 ID，在临时目录生成数据，不引入固定路径或本机全局 Skill。变更前后分别保留测试和实际命令的退出状态。
