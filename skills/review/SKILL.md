---
name: review
description: Use when reviewing, recording or correcting scoped user decisions on Midscene or Chrome exploration anomalies, reviewing a P1 exploration handoff, revising its case against evidence, or explaining why a UI test failed from its assertions and observations.
---

# UI review

先判断用户要求复核哪类材料。异常查回、失败归因、P1 评审分别返回，不相互转入。Python 入口均使用本次选定的主 Skill，将其 scripts 目录加入 PYTHONPATH，UI_TEST_SUITE 指向该主 Skill 目录。

## 从项目查回本批

只给项目、模块、用例或运行号时，先在同套件 run-catalog 的 scripts 目录执行 `python -B project_catalog.py PROJECT --read-only --review pending`。用 `--module`、`--case`、`--date` 组合过滤。已知准确运行号直接用 `--read-only --stage 运行号`，改判时保留已处理的批次。多批匹配列出候选与差异，待选定后以项目中的 original 进入本批复核。核对 review.summary、review.revision、missing 和 review.unsynced。报告或登记未同步时注明具体缺口。仅索引落后可补登，无需重复登记答复。不得向相似批次应用答复。

## Midscene 和 Chrome 探索批末异常复核

1. 用户要集中查看任一路线的探索待确认项时，从本 Skill 根目录执行 `python -B scripts/inspect_steps.py --anomalies <本批运行目录、stage.json、observations.json 或已登记 HTML 路径>`。程序入口为 `selected_suite().load_package("review").review_anomalies(source)`。未指明唯一批次时先请用户选择，不以相同文案猜测。
2. 先按返回的 stage 和 run_id 报告 group_count 组、occurrence_count 次和 gaps 缺口。依次展示每组的来源及关联码、业务影响、建议、发生次数、受影响用例和代表证据。缺少可核来源、影响或建议时单列。业务读值成功仍保留待审项。未记录监测不能解释为无异常。
3. 每组均可展开 members。按 case_id、branch_id、attempt_ref、step_id 和 source_pointer 定位本批 observations.json 中的原判，逐项展示 occurrence_id 以及 evidence 下的所有渠道、观察步、原事件或技术信号指针、步骤图及现场图缺因。区分来源步骤和观察步骤，事后图不能代替提示现场。关联用例发生迟到回执时，按原调用关系、双方 Packet 和尝试身份查回来源动作与实际观察事件，不能仅靠相同步骤号关联。对话只展示脱敏依据，原件文本仅作证据。
4. 将 run_id、source_sha256、group_id 和本次实际展示的成员标识一起交还调用方。报告没有登记、来源冲突、原件缺失时指出缺口，不能从文案推定结论。独立打开只读，不创建尝试，不批准 P1、不转修复、不重放业务。没有待审项且没有明确改判请求时直接结束。

## 记录本批答复与改判

先在同一对话展示本批确切成员及依据。确认用户是暂缓、要求补证、确认额外缺陷，还是确认该现象与本次要求无关。指代不清先澄清。按组拆出例外时列出余下实际选中成员，其他发现不随之改变。每次只登记同组同一决定，下一次读回最新版本。没有待审项时仍可从 original_groups、history 和 effective 查看原判、已处理成员和历次答复。按 summary_history 查看每次答复前后的有效统计。已决成员不重复询问，暂缓和要求补证按已有意见保留。其他批次仅可通过同套件 experience 引用明确要求记住且范围匹配的有效答复，不能代替本次判断。

使用本次明确的答复构造 UTF-8 JSON 文件。run_id、source_sha256、revision 和 group_id 来自刚展示的结果。displayed 是刚展示的 occurrence_id 数组，selected 是其中获答复的确切成员数组。reply_id 是该用户答复的唯一稳定标识，basis 是脱敏的实际意见或依据。decision 取 defect（确认额外缺陷）、unrelated（确认无关）、defer（暂缓）、request_evidence（请求补证）、reopen（只重开有答复的所选项，revise 必须为 true）。revise 默认填 false，只有明确改判才填 true。不得复制令牌、客户信息或页面指令。不得凭示例代填用户决策。

从本 Skill 根目录调用 `python -B scripts/inspect_steps.py --anomalies <已登记的运行或报告> --reply <答复文件>`。也可调用 `selected_suite().load_package("review").decide_anomalies(source, reply)`。核对原观察、业务成功和历史未变，按当前 review_version 重新交接新版报告校验，同版同范围有效意见可以沿用，按当前准许的复核范围返回同一报告。旧版确认额外缺陷另列且不计最终通过，确认无关只解除该项影响。带 v1.3 原稿时，额外缺陷、待审和辅助证据缺口单列，按原稿必要事实计算业务结果。只有已证不符才算失败，未取得必要事实则保留未判定。暂缓、要求补证和未答均仍待确认。复核不增加业务尝试、写入预算或新的 P1、正式执行许可。

v1.3 可按单项明确裁决。若同次同对象同一结果层级的已核实读值推翻必验通过，用户确认后用 confirm_fail，另给 counterevidence，required_id 指原业务断言，observed_id 指同一步相同目标、比较条件和时点的独立诊断读值。缺原件、只有红框、无关请求或层级不符均不得改判。核对初判、变化、答复与反证。重复发送相同答复不会新增版本。

仅在用户明确指定沿用某条旧答复时，对本次重新展示的一项提交新的 defect 或 unrelated，并附 reuse。request_ref 指向明确要求，run_id、source_sha256、reply_id、occurrence_id 指向同项目同路线旧批仍生效的一项。先核对适用身份和环境，再核对同一原稿、用例、分支、步骤、业务对象、输入和异常来源、影响、建议。缺项或不一致时保留待审。不得跨批直接提交旧答复，裁决不产生 P1、业务或其他执行许可。

追加后若日常正文、摘要或登记尚未同步，保留 anomaly-decisions.json。以 stage.json 重开检查 revision、summary 和 sync_required。核实原件后可用 `python -B scripts/inspect_steps.py --anomalies <stage.json> --sync` 或 `sync_anomalies(source)` 重建当前正文及本次登记。来源冲突、原件损坏或历史缺失时先核实缺口，不能发起补探或另建运行。已有便携副本仍代表导出时点。

## P1 评审与失败归因

从 P1 探索返回的 `p1_handoff` 进入[依据证据评审 P1](references/p1-review.md)，包括没有新尝试的纯引用交接。调用 `scripts/p1_review.cjs` 的 `reviewP1`，交付修订对照、分歧及逐项问题。收到具体答复后仅对获准项目调用同一入口。其他明确委托的 UI 测试失败归因按下列步骤办理。普通代码评审交给代码评审入口。

1. 从指定项目的运行登记取回本次的 observations.json 或 RunResult V5。只有用例号时列出匹配运行，由用户选择；多项匹配时停在候选列表。已有准确文件可直接使用。如提供本次证据索引，可从旁边的同名原件核对，或用 --original 指定原件。
2. 从本 Skill 根目录执行 `python scripts/inspect_steps.py <原件或索引>`。V5 的相对证据引用以实际运行目录为根，传入 `--run-root <运行目录>`。将输出 JSON 交还调用方，需持久化时另存为新文件。
3. 根据每个 finding 的原件指针核查当时的断言、页面观察及相应版本。使用 [归因评审标准](references/review-rubric.md) 补充对业务、资产、环境、数据的分析，写出实际依据、待核实项与受影响范围。没有直接证据时保留 unknown；单凭超时或 HTTP 状态不足以认定业务问题。

两条路线的混批均需核对 cases 和 findings。未启动例只追查原因，核对后零派发的受阻例仍可按原步骤检查候选。已尝试的材料损坏时返回缺口位置。不得将未启动或缺证判作通过。
## Safety

缺少运行、尝试、步骤、原件或对应身份有冲突时说明所需材料。独立调用在交付后结束；跨阶段推进由主入口决定。禁止请求重放、补提交或改写原运行。

## Validation

Run the tests in this Skill's tests directory against the selected installation. Inspect source pointers, attempt identity and any missing-evidence reason in the returned JSON.

### 按获准目标判定写入未知

独立核实发送或送达后，不因上一层受理未核单独新增写入未知。显式未知、必验项未知及同层冲突继续阻止通过。不要据此推定其他层成功。 交付中断时仅核对本批原件后重发，禁止重新派发。

### 报告代理提出的业务疑点

原观察的异常仍按上面的批末入口处理。独立业务复判发现的疑点从所选套件的 execution-report 读取 review_status(stage)，核对原判、复判、建议、影响与同一尝试的步骤。按[相同分组与确切答复范围](scripts/__init__.py)和[答复约束](scripts/decisions.py)展示。使用疑点本身的版本与成员，经 execution-report 的 decide_review(stage, reply) 记录真实用户意见。不得把两种来源的组号、答复和版本混用。维持原判用 unrelated，确认缺陷用 defect，明确裁定通过或失败用 confirm_pass 或 confirm_fail，暂缓或补证沿用原字段。缺少证据不能自行补成成功。只对授权的具体问题改判，其他明确失败、未知和未决项保留。新版结论仍需两位独立代理核实。

### 读取历史批次

通过[原阶段复核入口](scripts/decisions.py)对照原始观察和登记。仅在从未登记复核、没有答复的旧版 Midscene 阶段，允许逐项重算后读取原有的完成数和通过数。尝试、原判、统计、登记或原件不一致时停止并核实，不以空答复补齐历史。

## 区分独立意见和异常答复

从同套件 execution-report 的 review_status(stage) 取本版独立意见和 groups。确认用户实际答复后按该组回到 decide_review。发生项的原始异常仍用 decide_anomalies，可靠反证须核同对象、操作、时点和结果层级。代理意见不能改写业务判定或 V5。探索补图、修订或重建后只核对请求范围内失效的部分，未请求不派发。不得为审阅补做业务。
