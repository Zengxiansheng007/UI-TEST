# Web 隔离检查

在仓库根目录使用 Python 3.11、Node.js 24 和 [Python 测试依赖](../../tests/isolated-requirements.txt)。在独立 Python 环境中可用 `python -m pip install -r tests/isolated-requirements.txt` 准备依赖。测试本身不安装软件，不要求账号、业务页面、模型或浏览器。

```sh
python tests/run_isolated.py
```

[PR 工作流](../../.github/workflows/web-isolated.yml) 在拉取请求上调用相同命令。要核对远端结果，须在对应提交的 Actions 日志中查看实际回执。

## 如何读结果

只运行 [清单](../../tests/isolated.json) 中逐一列出的文件。每个文件在独立进程内串行执行。观察样本使用合成事件核验超时、自然请求归属与冲突回执，跨路线样本检查 P1 对既有事实的引用，报告样本检查相对原图、断链和错误归属。命令自测在临时目录内同时制造 Node 与 Python 断言失败，核对非零退出与两个场景名，再恢复并复测。

输出为 JSON。按 `group` 和 `file` 定位检查，`passed` 是通过数，`failures` 列出失败场景，`error` 表示测试进程或结果读取异常，`skipped` 单列跳过，`not_run` 说明清单外范围。失败、跳过或空运行返回非零。详细断言与临时 JUnit XML 不上传。需要排查时在本机对相应文件运行 `node --test <文件>` 或 `python -m pytest <文件>`，Python 用例依赖的仓库导入路径见 [入口](../../tests/run_isolated.py)。

## 扩展清单

新增可重复的离线正例与反例后，把仓库相对路径加入对应组。Node 文件使用 `.test.cjs`，Python 文件使用 pytest。场景名和参数 ID 仅使用可公开的合成标识。使用临时目录存放原图和运行数据，不调用业务、外部模型或本机全局 Skill。保持失败对照可在临时副本中复现并恢复。

本命令通过仅表明清单内隔离检查通过。全仓、真实 Midscene、官方 Chrome MCP、客户项目写入与独立审阅均须另行核验。
