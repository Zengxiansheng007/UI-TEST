# 正式阶段的本地验收样本

本组脚本用于 #168 的独立验收。浏览器只读本机合成 HTML，按钮仅改变当前文档。样本不连接应用服务，不使用模型。需安装 Python 3.11、项目现有 pytest 依赖、Playwright 和本机 Chrome。只有获得本次合成样本正式许可后，才运行 `sample.py`。不要将它纳入自动收集或并发执行。

## 从仓库根目录启动

将 `$out` 设为新建的本机空目录，位于仓库外。PowerShell 示例使用本机已有 Python。以下脚本依赖 Python 断言，禁止优化模式。

```powershell
$python = (Get-Command python).Source
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
$env:UI_TEST_SUITE = (Resolve-Path skills/ui-test).Path
$env:PYTHONPATH = "$env:UI_TEST_SUITE;$env:UI_TEST_SUITE/scripts;$env:UI_TEST_SUITE/tests"
& $python -B -X utf8 tests/formal_stage/sample.py "$out/run"
```

先核对仅提供探索许可的拒绝，再检查正式批次串行调度的两个节点。只有第一个节点可以保存一次。回执显示已受理，末步预期已送达，故意让断言失败。第二个节点没有预算，在执行前被拒。正式派发预期退出 1，验收脚本核实这些事实后退出 0。若异常停止，先核对原进程、日志、预算和回执，写入未知时不得重提。

## 读取封存结果

仅在上一项退出 0 后继续。以下每条命令也分别检查退出码。首次读取在独立意见登记前进行，后续查询使用原登记和回执。

```powershell
& $python -B -X utf8 tests/formal_stage/verify.py "$out/run/yes" "$out/editions"
& $python -B -X utf8 tests/formal_stage/recovery.py "$out/run/yes" "$out/archive"
& $python -B -X utf8 tests/formal_stage/faults.py "$out/run/yes" "$out/defects"
& $python -B -X utf8 tests/formal_stage/offline.py "$out/editions/verified.json" "$out/editions/rebuild-delivery.json" "$out/archive/recovery.json" "$out/read"
```

- `verify.py` 核对本次 V5、实际尝试、无预算节点、原图和登记，从只读批次生成新的独立报告。两次查看不产生意见。
- `recovery.py` 和 `faults.py` 仅用于本样本。夹具以 project.json 启动，没有在项目入口绑定版本。先在新副本内用封存上下文的 runner_digest 校验原脚本，再补登记，保留原始 stage.json。前者在归档核验成功后仅释放新副本中的已批准文件，恢复到另一个目录。后者在另一副本内模拟缺图、跨步骤错绑和把失败写成通过。
- `offline.py` 用离线 Chrome 实开四个入口，检查失败、未执行、图片字节、展开、缩放和关闭后的焦点。
- 由宿主分别使用 `initial.json` 中的 delivery 和 `rebuild-delivery.json` 派发对应版本的业务和格式独立复核。保留业务首判与对照结论、格式实开记录及两类收件状态。缺意见或存在未解决争议时，不得宣称双检合格。上述脚本不派发复核，也不代写意见。
