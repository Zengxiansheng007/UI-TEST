---
name: run-catalog
description: Register or replay UI test stages and attempts and retrieve the script or exploration plan used at that time. Use when given a project and original stage record, stage, case, branch or attempt ID.
---

# 运行登记

给出项目根目录和查询条件。使用所选主 Skill 的套件目录解析本入口，将该主 Skill 的 scripts 目录加入 PYTHONPATH。用 Python 执行本入口的[运行查询命令](scripts/project_catalog.py)。

- 只给项目目录时，重放该项目运行目录中的 start.json、事件与 stage.json，生成 runs.sqlite3 和可离线打开的 index.html。生产入口继续通过阶段开始、尝试登记和阶段封存保存原件。
- 在离线目录按「探索」筛选两条路线，逐次显示 `explore-midscene` 或 `explore-chrome`。查询结果同时提供原阶段身份、阶段分类和执行方式。带已核对的计划摘要的 Chrome 原件提供该轮计划路径和摘要。
- 给出原件时，在项目目录后加 `--original "运行/.../stage.json"`。接受项目内准确的 start.json 或 stage.json。按标识检索使用 `--stage`、`--case`、`--branch`、`--attempt`，可组合限定。
- Chrome 多例计划按用例、分支和尝试核对。计划未启动只列用例，不增加 attempts。已核对的尝试可按 source_pointer 查回原件及实际派发数。缺少已执行的步骤时，核对 missing 中的原件路径与缺口位置。
- 按项目时区的阶段开始日查找用 `--date YYYY-MM-DD`。阶段类别用 `--category 探索` 或 `--category playwright`，执行方式用 `--method explore-midscene`、`--method explore-chrome` 或 `--method playwright`。`--stage` 仍指运行号。用 `--status` 过滤每次尝试的状态或无尝试时的用例状态，用 `--version` 反查实际版本。条件同时生效，对应 SQL 的 run_attempts 和按 stage_id 关联的 stage_routes。
- 只有业务目标时，从项目根的 index.html 查找当前业务名称和用例分支，按开始日与阶段缩小范围。对照报告的用例、尝试和原步骤，按图片索引中的相对链接及摘要核实可打开的图。历史来源可能指向当时的临时位置。初始结果有多个候选时列出差异，请用户确认无法消歧的部分。
- 原登记从未定义绑定字段的旧 Chrome 阶段，按观察记录的摘要和运行、用例、分支及尝试身份核实原计划，以 `sha256:摘要` 表示其计划版本。核实失败保留原状态并标出缺失绑定。执行原件或证据索引缺失见 `missing`。无尝试的预留用例不计入尝试次数。
- 逐次返回项目相对路径、历史版本、绑定的脚本或计划、依赖和阶段报告。多个匹配阶段列为候选供选择，找不到标识或原件则返回对应状态及缺项。对照哈希后按历史绑定打开文件。项目不明时先确认项目入口。
- 项目旧命令 project_catalog.py PROJECT 可继续刷新两个索引。交付结果后返回请求方。

## 查找 Chrome 待审批次

从本 Skill 根目录运行 `python -B scripts/project_catalog.py PROJECT --read-only --review pending`。只读模式在内存中重放，不写项目或刷新磁盘索引。可叠加 `--module 模块名`、`--date YYYY-MM-DD`、`--case 用例号`、分支及尝试。模块按本批主入口和共享入口匹配。限定待审用例、分支或尝试时，仅匹配其自身尚待确认的发生项。已有准确运行号时直接使用 `--read-only --stage 运行号`，包含已处理的批次。支持 `--review resolved` 与 `--review unavailable`。旧材料没有复核事实时不推断通过。

按 stage_type、stage_id、local_date、original 和 report_ref 列出 Midscene 和 Chrome 候选。多批匹配时待用户选择后，才交给本套件的 review 读取原判、历次答复或登记新决定。review.entry_refs 为同一报告的模块入口。stage_reviews 每批一行，review.summary 和 review.cases 为重算后的批次和用例结论。原尝试 status 保留当时状态。改判后查看 review.cases 的有效结果，有 Chrome 计划绑定时同时对照 original_final_passed 与 final_passed。

先检查 missing、review.sync_required 和 review.unsynced。报告或摘要落后时说明未同步，使用已核清原件的复核同步入口。单独登记中断可用原项目命令刷新再只读核对。原件或历史缺失、身份冲突时说明具体缺口，不按近似名称补齐。查回及补登不派发业务动作。

## 首次登记与补登

确认首次交付的日常报告末尾、同批 stage.json 以及按原件查回的尝试都指向执行时入口。Chrome 计划按原摘要和实际尝试绑定，Midscene 使用所选计划快照，正式执行使用封存上下文中的脚本及依赖。登记提示 catalog_error 时保留原件和报错，恢复后刷新项目索引，再按原运行号查回。没有阶段原件时先检查原交付缺口。重发只读原件。不得拿当前脚本填写历史缺项。

## 独立登记

在已选定套件的 Python 进程中，以 `owner = selected_suite().load_package("run-catalog")` 取登记入口。调用 `owner.stage_started(project, stage, stage_id, started_at, owners)` 保留原阶段和用例分支身份；每次实际尝试调用 `owner.record_attempt(project, stage, stage_id, case_owner, attempt)`。以上 project 传入绝对 Path，owners 的每项含 case_id、branch_id，attempt 含当次 attempt_ref、status 及已有版本绑定和证据。已有完整封存记录时调用 `owner.register_stage(project, record)`。查询已有记录使用上一节命令。

## Validation

比对阶段原件的阶段、用例、尝试与返回身份。以同一项目重复刷新，核对 SQLite 的 run_attempts 及离线 HTML。历史版本依绑定的 entry 与 sha256 判定。源码路径当前可以已换版。

## Safety

读写范围为所选项目的本地索引与登记文件，查询无需页面操作、模型或网络。

### 查回探索阶段的四项结论

按运行号查询带 v1.3 原稿的探索，核对 `assessment_summary` 及各次尝试的 `assessment`。整批 v1.3 的 review.summary 与 assessment_summary 应一致。核对总例数、完成数、业务结果、待审组与发生次数、辅助图待补张数和写入风险，已确认额外缺陷单列。按报告或 stage.json 用同套件 review 查询历次依据，补登不再执行页面。未启动用例从 `cases` 查回，不计一次尝试。目录和报告均展示原稿来源、观察位置、实际操作者及断言者。核对复核版本和缺项后再引用，旧记录保留原版本与判定。

## 查回独立意见

用 `--read-only --stage 运行号` 核对 matches 中的 independent_review。按 requested、states、pending、version、results、retained 和 invalidated 查实际请求、结论、覆盖及失效范围。进入 report_ref 查完整意见与依据。缺少登记或版本冲突时标明未核实。review 单列批末异常答复。查看、补登和刷新目录不启动复核或业务。

### 两路按调用顺序查回实际计划

两路交互计划按运行号、路线、计划原字节摘要、用例、分支和尝试核对。按原观察记录顺序查回 attempts，用 source_pointer 定位原尝试，按用例或尝试筛选不改变身份。已有登记明确缺绑定时仍列缺口，旧 Chrome 仅在原登记无绑定字段且有可核实的原计划和观察摘要时显示对应历史版本。

### 分段任务与历史查询

用 --read-only --stage 运行号 或 --read-only --case 用例号 --branch 分支号，从 matches 中核对各段 report_ref、attempts 和 task_progress。按 segments 的原运行号查当时登记、计划和尝试。分别核对 checked、remaining、business、continuous、writes、limitations。外部代办只列实际归属和写入，候选差异不计独立完成。核对生成报告时与查询时的原件是否一致。新增代办或发现原件冲突时保留旧判，有重发要求时按原运行重发，再刷新目录。旧版没有分段绑定时只列已有事实。
