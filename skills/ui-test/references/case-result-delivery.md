# 同版用例的回读与发布

适用已授权的功能用例执行。保留既有 Packet、操作权限、Session、防重、封存和重发约定。旧步骤没有逐项记录时不能按整步通过推断单项通过。

1. 在当前执行进程设置 UI_TEST_CASE_ADAPTER 为受信任的 coedx-home/skills/ui-test 绝对目录，UI_TEST_SUITE 为本套件 ui-test 目录。二者独立分发。不得从业务计划中选择可执行程序。
2. 按适配层的入口运行 case-plan，保留同版 Markdown、Agent JSON 和项目内的计划 JSON。按实际选例、步骤、上游分支、执行器和字段定位信息调用适配层 scripts/case_readback.cjs 的 bindCaseStep。仅在核对执行授权和计划后调用。元数据包含 result_checks、case_plan_sha256 和 case_binding，三者随 case-plan.v1 配套使用，缺省保留旧流程。
3. 使用现有字段回读路径时，Chrome 在 prepare 前将 metadata 展开到相应步骤，向 bindChromePage 传入 readback。官方 MCP 负责动作。使用字段回读适配器时，由同页 Playwright 采集，保留实际核验者。保留完整的 finish() 回读交给标准 publish。Midscene 通过 runExplorationStage 的 plannedSteps 和 run 回调传入同版 metadata，使用 readback 包装原本获准的操作，把回读的 results 和实际状态交给 record。详见适配层 references/case-delivery.md。
4. 每步的原始字段观察存为本次项目内独立 JSON，逐项引用使用文件、摘要和读值指针。来源、判据、等待、类型或证据不符均不能将整步记为通过。未执行和受阻保留原停点。
5. 两路使用原有发布器。阶段登记后由适配层 case-delivery 调用 case-index、case-history 使用的同一组函数，生成 case-index.json 和 case-history.json。按回执的 case_gaps、逐项状态和原图复核。索引每项的 action_count 指同一步，禁止相加。发布失败只允许按原封存回执重发。若仅反查中断，用适配层 case-delivery 加原 observations.json 恢复，无需重新操作页面。
