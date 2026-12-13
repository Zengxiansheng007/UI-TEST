# Web 隔离检查

在仓库根目录用 Python 3.11、Node.js 24 和[测试依赖](../../tests/isolated-requirements.txt)。两种运行时都要能从 PATH 找到。在独立的 Python 环境中可用 `python -m pip install -r tests/isolated-requirements.txt` 准备依赖。检查本身不安装软件，无须浏览器、业务账号或模型。

```sh
python tests/run_isolated.py
```

[拉取请求工作流](../../.github/workflows/web-isolated.yml) 使用相同命令。对照实际 PR 的检出提交、`manifest_sha256`、各文件的成功和失败场景、跳过项和退出码。摘要只绑定[清单](../../tests/isolated.json)的原始字节，代码版本还需核实 Git 树。工作流配置检查不能证明 PR 已触发。

## 检查范围

从所选套件的 [ui-test 主流程](../../skills/ui-test/references/selected-workflow.md)、[Midscene](../../skills/explore/references/exploration-delivery.md) 或 [Chrome](../../skills/explore-chrome/references/p0-runtime.md) 的 Special exploration paths 查找动态目标、交互式与关联用例。先核实实际监测、授权和写入保护能力，再选入口。测试不访问业务页面。模型、MCP、页面、网络事件和审阅回执使用合成替身，所选套件的执行、发布、判定与读取代码实际运行。

| 组 | 正常和错误对照 |
| --- | --- |
| execution | 核实三处导航和模块。标准与交互式选择均核对原动作、页面回读与双通道。交互时换页、目标歧义不得派发，事后补写不能证明自动监测。 |
| observation | 已监测零事件与缺通道分开。原预期禁止报错时，漏配或人工声明不算通过。保留自然回执冲突、取消和迟到归因。 |
| report | 关联时间线从调用方到被调用方再返回。核对错序、冲突、缺失的原会话、双检版本与换图重验。 |
| screenshots | 核对原图、归属、摘要、查看链接与截取范围。过窄图、邻步替代和断链不能补齐证据。 |
| linked | 同一对象只接续一次。核对调用前后顺序、动作数、权限变化、写入未知与中断恢复。 |
| cross-route | 两种来源乘两种消费路线。可复用已证实的终态，不能据此证明全程无错。全覆盖时业务动作、新运行和新报告均为零。 |
| preservation | 检查首版计划及尝试身份、正式 V5 和归档恢复。旧版、内容损坏及身份不符不能误配。 |

[主入口预约](../../skills/ui-test/tests/test_interactive.py)与[同页核验和写入保护](../../skills/ui-test/tests/interactive.test.cjs)覆盖[受控交互流程](../../skills/ui-test/references/interactive-exploration.md)。分别在 [Midscene](../../skills/explore/tests/interactive.test.cjs) 和 [Chrome](../../skills/explore-chrome/tests/interactive_actor.test.cjs) 检查实际适配器对合成执行回执的处理，再由[发布回归](../../skills/ui-test/tests/test_interactive_publish.py)核对两条路线的动作归属、原步骤和登记。清单按包内完整路径区分同名文件。

[选择方式配对](../../tests/test_entry_parity.py)对 Chrome 的同一业务回读和闪现提示分别走标准、交互式入口。Midscene 对相同目标分别注入无提示、300 毫秒提示和反馈观察不可用。检查独立动作记录、监听状态、原步骤回执与报告统计。300 毫秒为合成事件时刻差，不表示检测上限。无触发、无覆盖、已覆盖却漏检、无事却误报和错归属需要分别检查。没有事件记录不能直接推出未发生异常。

## 结果和复查

每个文件在独立进程串行运行。JSON 的 `group`、`file`、`successes`、`failures`、`skipped` 及 `exit` 定位场景。`error` 表示进程或结果读取异常，`not_run` 说明未运行范围。跳过、失败或空运行返回非零。详细断言与临时 JUnit XML 不上传。命令自测在临时目录中制造和还原 Node 与 Python 断言失败，检查进程退码及脱敏结果。

需要复查时，在相同提交的干净副本直接对目标文件运行 `node --test <文件>` 或按[入口](../../tests/run_isolated.py)里的导入设置运行 `python -m pytest <文件>`，不要用筛选结果代替统一命令。隔离样本只能证明清单内的行为。全仓、真实模型、官方 MCP 操作、实际业务效果和独立审阅均需另行核实。

扩展执行入口时同步核对三处场景导航和[配对测试](../../tests/test_entry_parity.py)，把可重复的离线正反对照加入对应组。Node 文件使用 `.test.cjs`，Python 文件使用 pytest。使用公开的合成场景名和参数 ID，在临时目录生成数据，不引入固定路径或本机全局 Skill。变更前后分别保留测试和实际命令的退出状态。
