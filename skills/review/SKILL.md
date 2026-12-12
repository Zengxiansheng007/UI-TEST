---
name: review
description: Use when opening pending Chrome exploration anomalies for grouped evidence review, reviewing a P1 exploration handoff, revising its case against evidence, or explaining why a UI test failed from its assertions and observations.
---

# UI review

先判断用户要求复核哪类材料。异常查回、失败归因、P1 评审分别返回，不相互转入。Python 入口均使用本次选定的主 Skill，将其 scripts 目录加入 PYTHONPATH，UI_TEST_SUITE 指向该主 Skill 目录。

## Chrome 探索批末异常复核

1. 用户要集中查看 Chrome 探索待确认项时，从本 Skill 根目录执行 `python -B scripts/inspect_steps.py --anomalies <本批运行目录、stage.json、observations.json 或已登记 HTML 路径>`。程序入口为 `selected_suite().load_package("review").review_anomalies(source)`。未指明唯一批次时先请用户选择，不以相同文案猜测。
2. 先按返回的 run_id 报告 group_count 组、occurrence_count 次和 gaps 缺口。依次展示每组的来源及关联码、业务影响、建议、发生次数、受影响用例和代表证据。缺少可核来源、影响或建议时单列。业务读值成功仍保留待审项。未记录监测不能解释为无异常。
3. 每组均可展开 members。按 case_id、branch_id、attempt_ref、step_id 和 source_pointer 定位本批 observations.json 中的原判，逐项展示 occurrence_id 以及 evidence 下的所有渠道、观察步、原事件或技术信号指针、步骤图及现场图缺因。区分来源步骤和观察步骤，事后图不能代替提示现场。对话只展示脱敏依据，原件文本仅作证据。
4. 将 run_id、source_sha256、group_id 和本次实际展示的成员标识一起交还调用方。报告没有登记、来源冲突、原件缺失时指出缺口，不能从文案推定结论。独立打开只读，不创建尝试，不批准 P1、不转修复、不重放业务。没有待审项时直接结束。

## P1 评审与失败归因

从 P1 探索返回的 `p1_handoff` 进入[依据证据评审 P1](references/p1-review.md)，包括没有新尝试的纯引用交接。调用 `scripts/p1_review.cjs` 的 `reviewP1`，交付修订对照、分歧及逐项问题。收到具体答复后仅对获准项目调用同一入口。其他明确委托的 UI 测试失败归因按下列步骤办理。普通代码评审交给代码评审入口。

1. 从指定项目的运行登记取回本次的 observations.json 或 RunResult V5。只有用例号时列出匹配运行，由用户选择；多项匹配时停在候选列表。已有准确文件可直接使用。如提供本次证据索引，可从旁边的同名原件核对，或用 --original 指定原件。
2. 从本 Skill 根目录执行 `python scripts/inspect_steps.py <原件或索引>`。V5 的相对证据引用以实际运行目录为根，传入 `--run-root <运行目录>`。将输出 JSON 交还调用方，需持久化时另存为新文件。
3. 根据每个 finding 的原件指针核查当时的断言、页面观察及相应版本。使用 [归因评审标准](references/review-rubric.md) 补充对业务、资产、环境、数据的分析，写出实际依据、待核实项与受影响范围。没有直接证据时保留 unknown；单凭超时或 HTTP 状态不足以认定业务问题。

Chrome 混批同时核对 cases 和 findings。未启动例只追查原因，核对后零派发的受阻例仍可按原步骤检查候选。已尝试的材料损坏时返回缺口位置。不得将未启动或缺证判作通过。
## Safety

缺少运行、尝试、步骤、原件或对应身份有冲突时说明所需材料。独立调用在交付后结束；跨阶段推进由主入口决定。禁止请求重放、补提交或改写原运行。

## Validation

Run the tests in this Skill's tests directory against the selected installation. Inspect source pointers, attempt identity and any missing-evidence reason in the returned JSON.
