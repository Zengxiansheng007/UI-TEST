# 已写完的 P1 如何交给评审

从选定 explore 安装的 `scripts/exploration_stage.cjs` 调用 `runP1Exploration(options)`。沿用 P0 的项目输出根目录、已授权页面、PlaywrightAgent、agentOptions、python、maskSelectors 和 captureUnknown。传入已经确认可执行的 P1 初稿和必要的抵达操作。只能使用允许写入普通项目证据的材料。

```js
const delivery = await runP1Exploration({
  outputRoot, runId, page, PlaywrightAgent,
  draft: {id:'P1', version:'1.0', status:'complete', steps:p1Steps},
  p0: {id:'P0', steps:p0Steps, observations:p0Delivery.observations,
       run_id:'p0-original', branch_id:'P0', attempt_ref:'1'}
});
```

P1 每步须具有常规页面步骤字段，加上非空的 step_id、condition、action、expected_result。用 requires 数组列出为了执行本步必须重走的前序 P1 step_id。依赖可传递，执行保持初稿顺序。P0 用例步骤以同样的四个业务字段逐项比较。P0 尚无任何实跑时，显式传 observations 为 null。只要输入了观察文件，就须指定可唯一定位的运行、分支、用例及尝试。

P0 运行应在页面步骤中写明 condition 和 expected_result。对照时读取该次尝试归档的 observations.json，校验所绑定的原始页面计划 SHA-256，从当时的条件、动作、预期、实际操作方式和断言回读核对覆盖情况。旧记录缺少这些材料、目标或断言不同，均不足以直接引用。P1 在同一控件改变条件时会单列为新分支。

选定的 P0 可来自 Chrome。P0 的已封存页面计划和 Midscene P1 初稿均以 business_object 登记精确业务控件及其限定范围。Chrome 计划使用 intent 保存业务动作文字，并保留 condition、expected_result、输入值和独立断言。读取时校验同次尝试、原计划哈希、实际 MCP 动作和同页 Playwright 读值。MCP 的 fill 可以证明与同一控件及数据的 aiInput 对应的业务结果。坐标点击引用需要动作前原图、原图哈希、对应坐标以及独立核对的前后状态。涉及自然响应时同时核对来源和业务对象。条件、数据、字段或原件无法绑定时保留缺口。原 Midscene P0 的查法沿用既有契约。

返回 next_action 为 review，并交付 p1_handoff 绝对路径。JSON 的 schema 为 ui-test.p1-handoff.v1，保留 draft、p0 尝试标识和 entries。每条 entry 的 classification 为 reference、new-branch 或 insufficient-evidence。p0_step_ids 指向匹配的书面步骤，p0_ref 仅在核实原证据后填写。execution 为 not-executed、arrival 或 gap，后两者的 current_ref 指向本次 observations.json 和准确步骤。status 取自本次观察，未执行时为 not-executed。只引用 P0 的步骤可向评审显示“引用 P0，本轮未执行”。有缺口时沿用常规 stage 报告、观察和步骤证据，原 P0 材料保持不变。没有缺口时仅在项目 P1评审 目录新增交接文件，无需 page 或模型，亦无新增运行。
