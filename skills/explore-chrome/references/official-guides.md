# Chrome DevTools 官方指南

## 来源与发现

本套件引用 Google Chrome 发布的 [Chrome DevTools MCP v1.15.0](https://github.com/ChromeDevTools/chrome-devtools-mcp/releases/tag/chrome-devtools-mcp-v1.15.0)，对应提交 `73a2583e5c78860e73e3ec23f30a75463643a307`。[Codex 插件清单](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/73a2583e5c78860e73e3ec23f30a75463643a307/.codex-plugin/plugin.json) 声明了 `./skills/` 并固定服务器包为 `chrome-devtools-mcp@1.15.0`。已按该发布版本核对下面八个源文件与 frontmatter 名称。

在验收宿主的 Codex 用户级插件中配置该官方版本。启动一个新对话，从其实际 Skill 清单核对这八项都可用，记录宿主、插件版本、对话和发现结果。宿主可能为名称添加插件前缀，运行记录使用下表的官方短名。只有已核对的会话版本才能写入运行证据。源文件核对、新对话发现、当前会话工具可用性分别检查。

| 官方 Skill | 何时选用 | 官方源文件 |
| --- | --- | --- |
| `chrome-devtools` | 常规 Web 探索。定位与操作业务控件，回读当前页面，按需查看 UI 自然触发的请求。 | [SKILL.md](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/73a2583e5c78860e73e3ec23f30a75463643a307/skills/chrome-devtools/SKILL.md) |
| `troubleshooting` | MCP 初始化、Chrome 连接、页面列表或目标导航出现故障时排查。 | [SKILL.md](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/73a2583e5c78860e73e3ec23f30a75463643a307/skills/troubleshooting/SKILL.md) |
| `chrome-devtools-cli` | 用户另行要求并授权通过 CLI 编写或运行浏览器命令时参考。 | [SKILL.md](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/73a2583e5c78860e73e3ec23f30a75463643a307/skills/chrome-devtools-cli/SKILL.md) |
| `a11y-debugging` | 任务包含无障碍检查时，核对语义、标签、焦点、键盘导航或对比度。 | [SKILL.md](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/73a2583e5c78860e73e3ec23f30a75463643a307/skills/a11y-debugging/SKILL.md) |
| `cookie-debugging` | 任务包含 Cookie、会话状态、认证跳转或同意设置排查时参考。 | [SKILL.md](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/73a2583e5c78860e73e3ec23f30a75463643a307/skills/cookie-debugging/SKILL.md) |
| `debug-optimize-lcp` | 任务包含最大内容绘制（LCP）或主内容加载性能诊断时参考。 | [SKILL.md](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/73a2583e5c78860e73e3ec23f30a75463643a307/skills/debug-optimize-lcp/SKILL.md) |
| `inspect-in-devtools` | 需要在 Chrome DevTools 界面与工程师共同查看元素、面板、请求或评论时参考。 | [SKILL.md](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/73a2583e5c78860e73e3ec23f30a75463643a307/skills/inspect-in-devtools/SKILL.md) |
| `memory-leak-debugging` | 任务包含 JavaScript 或 Node.js 内存泄漏排查、堆快照分析时参考。 | [SKILL.md](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/73a2583e5c78860e73e3ec23f30a75463643a307/skills/memory-leak-debugging/SKILL.md) |

## 本轮选择与记录

先确认本轮由 Chrome 路线执行，然后按步骤和现场现象选择最少的适用指南。在本轮探索记录的 `official_guides` 数组中，为每项实际使用的指南保存 `name`、`version`、`reason`。理由写出触发该指南的当前任务或可观察症状。仅发现、推荐或候选指南不进入该数组。无实际选用时数组为空。

选用指南只继承已确认用例和路线的授权。需要更改宿主配置、切换路线、开启专用调试或执行超出批准范围的动作时，先取得该动作所需的授权。Chrome 路线通过宿主提供的官方 MCP 工具操作。CLI、其它浏览器工具、脚本写入和主动网络请求均不得替代本轮缺失的 MCP 能力。

| 场景 | 现场与指南使用 | 运行应保留的证据 |
| --- | --- | --- |
| 合成普通表单 | 用 `chrome-devtools` 定位已确认控件，完成授权操作，在同一页面独立回读结果。 | 记录 `chrome-devtools` 的版本，理由关联控件定位、交互和回读。保留实际调用与回读证据。 |
| Chrome 无法连接 | 真实工具初始化、连接或目标导航失败时可按需使用 `troubleshooting`。如已为流程使用通用指南，也保留该事实。 | 记录实际采用的排障指南、版本和原始故障。标明受影响步骤、已经尝试的工具调用与当前停点。 |
| 已展开列表缺少预期选项 | 成功展开列表并通过有效快照或原图确认选项范围后，判断实际可见选项及其业务缺口。列表加载或范围尚无法核实时记录观察未完成。 | 记录已执行的展开和回读调用、现场原件、实际选项及预期缺项。未作出选择的后续步骤保留为未执行。 |
| 宿主缺少必需能力 | 例如业务控件只能依靠视口图像定位，而宿主未提供坐标点击。停止受影响步骤。 | 记录缺失的具体能力、受影响步骤标识、已发生的真实调用及现场原件，缺图时写明原因。依据现有证据标记当前步骤和依赖步骤的状态。 |

独立验收用新对话逐个发出合成场景的业务目标与已批准范围，保留实际 Skill 选择、调用和原件。本表定义预期检查点。最终主流程对照引用实际探索记录。
