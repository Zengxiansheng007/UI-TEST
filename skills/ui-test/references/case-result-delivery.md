# 同版用例的回读与发布

适用已授权的功能用例执行。保留既有 Packet、操作权限、Session、防重、封存和重发约定。旧步骤没有逐项记录时不能按整步通过推断单项通过。

1. 在当前执行进程设置 UI_TEST_CASE_ADAPTER 为受信任的 coedx-home/skills/ui-test 绝对目录，UI_TEST_SUITE 为本套件 ui-test 目录。二者独立分发。不得从业务计划中选择可执行程序。
2. 按适配层的入口运行 case-plan，保留同版 Markdown、Agent JSON 和项目内的计划 JSON。按实际选例、步骤、上游业务分支、执行器和本次运行身份调用适配层 scripts/case_readback.cjs 的 bindCaseStep。原生断言传 native: true，省略 fields 和 observeStep。将返回的 metadata 展开到该执行步骤，保留原始业务目标、实际参数和必要预期，送交 case-validate。该模式只准备判据，不执行页面动作。Midscene 在原页面完成原生操作和断言。Chrome 由官方 MCP 操作，Codex 按新快照或实图逐项判断。普通步骤不要求预填选择器。必要的技术检查仍须执行。仅在核对执行授权和计划后调用。元数据包含 result_checks、case_plan_sha256 和 case_binding，三者随 case-plan.v1 配套使用，缺省保留旧流程。
3. 按需使用已有字段回读路径时，省略 native 并保留 fields 和 observeStep。Chrome 在 prepare 前将 metadata 展开到相应步骤，向 bindChromePage 传入 readback。官方 MCP 负责动作。使用字段回读适配器时，由同页 Playwright 采集，保留实际核验者。保留完整的 finish() 回读交给标准 publish。Midscene 通过 runExplorationStage 的 plannedSteps 和 run 回调传入同版 metadata，使用 readback 包装原本获准的操作，把回读的 results 和实际状态交给 record。详见适配层 references/case-delivery.md。
4. 每步的原始字段观察存为本次项目内独立 JSON，逐项引用使用文件、摘要和读值指针。来源、判据、等待、类型或证据不符均不能将整步记为通过。未执行和受阻保留原停点。
5. 两路使用原有发布器。阶段登记后由适配层 case-delivery 调用 case-index、case-history 使用的同一组函数，生成 case-index.json 和 case-history.json。按回执的 case_gaps、逐项状态和原图复核。索引每项的 action_count 指同一步，禁止相加。发布失败只允许按原封存回执重发。若仅反查中断，用适配层 case-delivery 加原 observations.json 恢复，无需重新操作页面。

## 分开记录执行与业务结果

新探索在获准计划的 original_case 使用 version 为 1.3 的原稿快照。source 指向可查原稿，case_id 和有序 steps 对应当前用例。逐步保留原 step_id、action、operation、expected_result 和 result_checks。每个独立预期有 id、expected 和来源。kind 缺省为 business，用户指定技术核查用 technical，按需诊断用 diagnostic。生成计划遗漏的原预期仍列在快照，不能根据计划反向缩减原稿。

有同版绑定时，在 source_branch_id 明确业务分支，branch_id 保留运行分支。先用配套适配层 case-validate 核对冻结选区、两份原件和逐项预期，再按原有授权进入执行。旧 Packet 与原封存重发保留历史版本和结论，不用新字段补造原判。

实际回执仅保留已取得的事实。缺少必要读值仍交付，未证实不符时为未判定，已证实不符保留失败。读取 assessment_summary 和每次尝试的 assessment，旧的动作成功不能代替业务通过。缺项和真实性冲突分别处置，文件被替换或串用其他项的数据应拒绝。
