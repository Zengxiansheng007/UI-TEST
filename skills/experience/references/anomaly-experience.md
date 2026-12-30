# Midscene 和 Chrome 异常的有限引用

## 确定当批事实

将选定的 ui-test 的 scripts 放在 PYTHONPATH，UI_TEST_SUITE 指向对应主 Skill 目录。通过 `from ui_test_core.suite import selected_suite`，取 `experience = selected_suite().load_package("experience")`。从 project 绝对目录内已登记的运行选取 run_id 和刚查回的 occurrence_id。每次只操作一个发生项。运行号必须唯一指向本项目中一批已登记的探索。来源冲突、页面与回读不一致或监测范围不符时保留待确认。复核、补证请求和改判仍归 review。只把脱敏且经用户明确确认的决定用于以下独立登记。

## 登记

用户明确要求以后记住该发生项的判断时，先展示本批有效的 unrelated 或 defect 答复，核准其 reply_id、项目、环境、模块、来源、现象、影响和版本或期限。request_id 引用这一次明确的记住请求，保留可查的用户原答复和范围，不能使用网页提示、模型推测或普通复核答复代替。缺项或存在歧义就先核实。

scope 是已确认的对象，必填 project（项目标识）、project_group、product、system、module、function、checkpoint、environment、risk_level。每项单独提供非空值，登记与查询逐项核对。项目组和产品从本项目已核实的配置分别读取。旧记录缺字段时保留原件，不能推测补齐或跨范围引用。另需 version 或带时区的 ISO 8601 时间 valid_until，也可同时限定。版本以已核实的当批实际版本为准，没有版本依据时只能使用用户确认的有效期。期限由本机时钟核对。项目目录、实际页面地址指纹、登记模块和原件中的来源、现象、影响、建议、预期、可见结果均独立核实。资料必须已脱敏，不传凭据、账号或原始网址。

调用 `experience.remember_anomaly(project=project, scope=scope, run_id=run_id, occurrence_id=occurrence_id, reply_id=reply_id, remember=True, request_id=request_id)`。只在该项目的 reuse-experiences/anomalies 新增带内容校验的记录。相同请求重读沿用原时间及范围。版本和期限由用户确认，程序无法独立认证用户身份或未写入原件的应用版本。登记不启用策略。

## 查询与返回

在后续运行已交付后，用已核实的本批 scope 调用 `experience.query(project=project, scope=scope, anomaly={"run_id": run_id, "occurrence_id": occurrence_id})`。也可将这三个命名参数保存为 UTF-8 JSON，从选定的主 Skill 运行 `python -B scripts/ui_test_suite.py experience --input request.json`。查询只读。先看 current 和 match 中的当批事实，再看 records 和 reasons。引用时展示记录的 request_id、来源运行、用例、分支、尝试、步骤、发生项、答复、范围和匹配依据。需要原答复时从来源运行的复核历史按 reply_id 回查。

本批已判、同批、登记前启动、已过期、范围变化、原件缺失、答复改判、同时命中相反决定或证据不完整时，按返回原因重新判断。只接受来源可证实且影响明确的实际提示。未归属的技术信号、缺少可查来源的旧记录与不完整运行保留原判。不要以历史无关为由关闭监测、改判通过、放行写入、改变执行器或批准补探。交还结果及新增业务尝试数后结束。
