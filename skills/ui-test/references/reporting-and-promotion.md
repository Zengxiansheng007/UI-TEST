# Reporting And Promotion

Read this reference when creating reports, reviewing run quality, or deciding whether to generate stable regression assets.

## Business Test Report

Use a Chinese HTML filename and include:

- scope, environment, role, and safety boundary;
- requirement/test-point coverage;
- normal, abnormal, boundary, permission, and downstream results;
- expected versus actual results;
- final route/state and strongest business evidence;
- defects, reproduction steps, severity suggestion, and evidence links;
- exclusions and unverified claims.

Do not include passwords, tokens, cookies, full private payloads, or unnecessary personal data.

## Agent Execution Quality Report

Use a separate Chinese HTML filename and include:

- Midscene attempted/verified pass ratio;
- model calls, latency, timeouts, retries, and repeated failures;
- false positives and false negatives;
- Playwright fallback count and reason;
- evidence completeness and redaction result;
- issue classification;
- repairs applied and re-run outcome;
- remaining risks and recommended upstream changes.

## Promotion Gates

Promote to Playwright/Hybrid regression only when all are true:

1. the requirement and expected result are stable enough to automate;
2. deterministic verification passes on repeated runs;
3. no unresolved business, requirement, access, or environment issue remains;
4. test data can be prepared and cleaned safely;
5. locators use stable contracts or a documented semantic fallback;
6. evidence is complete and reproducible;
7. the flow has bounded runtime and retry behavior;
8. maintenance ownership is known.

Choose:

- **Playwright** for stable, critical, high-frequency paths.
- **Hybrid** for changing UI with stable business checkpoints.
- **Midscene exploration only** for volatile or poorly specified flows.
- **Do not promote** when success depends on one shared environment run or unverifiable model judgment.

## Repair Gate

| Change | Gate |
|---|---|
| wait condition, locator scope, evidence index, report formatting | automatic |
| exploration wording or low-risk assertion clarification | automatic with re-run |
| test-data creation, update, cleanup, or business action | explicit confirmation |
| deletion, publishing, payment, permission change, production mutation | forbidden unless narrowly and explicitly authorized |
| weakening/removing an assertion to obtain green status | forbidden |


## 正式执行结束后的交付

正常 pytest 正式会话收尾时读取该会话的节点、尝试及已提交 V5，并输出一个可打开的阶段报告链接。
Codex 调度由最外层批次负责发布，同一批次的所有子会话汇总到一份 HTML。
将输出的 `UI-Test stage report` 链接直接交给工程师。报告目录同时包含 execution-summary.json 和 evidence-index.json。
这条链路需要 ui-test 与 ui-test-execution-report 两个并列技能包。报告生成失败时记录错误，按已归档结果重试交付。


### 正式步骤现场留图

项目运行时在现有动作和断言的边界调用 `ui_test_core.stage_capture.capture_step(page, step, context=context, run_root=run_root, point=..., object_ref=..., observation=...)`。传入本次执行上下文字典和当前 V5 步骤。核对输入后用 `pre_submit`，观察到明确业务回执时用 `receipt`，结果断言后用 `final`，等待终止时用 `timeout`。同步返回最终结果的页面可只记录一次实际结果。查询使用 `query`；额外核对使用 `author` 并传入 `reason`。同一步可多次调用，finalizer 将步骤及相对 evidence_refs 原样绑定本次 V5。

已确认使用测试数据的 Web POC，先独立核实正式授权、本次节点、项目和预算。Midscene 许可不适用于正式节点。项目适配从当前执行上下文复制 `context`，追加已核实 Packet 的 `scope`（含与当前项目组、产品、系统、test 环境逐项一致的 `poc`，来源 `source=confirmed-test-data`）和 `evidence_policy`（`screenshot_on_ui_change=true`、`business_values=poc-original`、`credential_isolation=true`）。项目或来源无法核实则停止相关动作和采集。勿改写封存上下文、V5、历史图或遮罩。

登录与恢复走本机凭据路径。逐次检查页面、嵌入框及传入文字，确认认证秘密已隔离才在采集上下文设置 `credential_isolated=True`。标准密码、一次性验证码及 `data-ui-credential` 字段保持遮挡。项目自定义认证字段须明确标识，不能仅依赖原先的遮罩选择器。不可隔离时禁止取图、回放或传输，不传秘密或原始认证头，使用安全停点说明并检查返回的 `missing_reason`。图注、读值、任务、接收人、提示使用已核实的页面业务原文，页面已有的星号不还原。POC 截图不采用 `data-ui-sensitive` 或项目 `mask_selectors` 附加业务遮罩。未声明 POC 的旧项目保留原有保护。

每个已执行步骤和每次尝试在页面仍可核实时调用采集，默认保存整页。只读、失败、受阻和未知也保留结果或停点。显式 full_page=False 仅作辅助视口。内层列表先保留原画面，仅在已确认可以安全滚动时追加一次 reveal=本页唯一目标定位器 的采集，核对真实整页里的对象和上下文。未执行部分保留原因。

同一尝试中的截图以对象、观察时点和业务状态归组。同一动作留下多图时，显式传入相同的 `object_ref`、`point`、`state_ref`。同一步内可用 `observation` 补充区分状态。跨步骤复用需有共同的明确状态标识和时点依据，通用图注或时点名不能证明同状态。用 `moment_ref` 区分各次写入。作者实际核对画面后可用 `preferred` 指定本组代表图。能读出对象与状态的图标 `support="direct"`（默认）；只提供上下文的图标 `support="context"`，保留在索引。只有回执本身满足用例目标且画面足以证明时，才给该图填写 `final_goal`，记录具体目标。后续状态变化另行记录。

### 在项目目录查询原有脚本和报告

在项目根创建 `legacy-sources.json`，列出要登记的项目内相对目录，例如 `{"directories":["旧用例/cases","历史报告"]}`。运行 `python scripts/project_catalog.py <项目根>` 并打开项目根的 `index.html`。同一批结果可通过 `runs.sqlite3` 的 `legacy_artifacts` 表查询。省略配置时仅登记新产物。

原报告链接以旧 HTML 所在位置为起点，保留其原有相对路径。生效脚本来自同一分支下可核实的 `active.json` 和发布清单。目录内多版脚本均保留路径；待核、缺件或失链条目给出原因及来源。私有目录和重解析点排除在扫描范围之外。
