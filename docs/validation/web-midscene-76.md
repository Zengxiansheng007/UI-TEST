# Web P0、P1 探索验证记录

对应 [UI-TEST #76](https://github.com/Zengxiansheng007/UI-TEST/issues/76)。本次验证使用合成表单。页面按钮、字段、弹层、浏览器视口、浏览器动作及本地 HTTP 请求均可独立观察。

| 验收 | 如何核对 | 结果与边界 |
| --- | --- | --- |
| AC-001、002 | 从正常探索入口将 Midscene SDK 绑定到 Chrome 页面。对照脚本准备、只读模型观察和真正的 SDK 点击。 | SDK 发起按钮点击，页面出现表单，Playwright 回读新字段。使用本机预设坐标响应，未检验外部模型能否自行找到按钮。 |
| AC-003、004 | P0 选择即时生效。P1 复用同一表单的进入步骤，补探定时生效，再运行一份由 P0 完全覆盖的 P1。 | 定时分支显示日期字段。抵达动作与补探动作均可追溯。完全覆盖时只有评审交接，未新建探索尝试，原 P0 观察文件字节未变。 |
| AC-005、006 | 区分同名占位控件。用成功、HTTP 200 业务失败、静默、错误对象、重复响应和缺业务字段核对页面及自然接口结果。 | 页面和接口结论分别保存。初始 P0/P1 只有一次即时选择 POST，评审显式同意核对定时选择后才增加一次定时 POST。 |
| AC-007 | 在本地真实控件上模拟模型受阻，比较获准接手、缺许可及结果未知，再查看报告。 | 已验证的原生及 ARIA 展开控件保留首次受阻和接手后的两个现场。未知写入停止依赖步骤。 |
| AC-008、009 | 在 Chrome 中采集原图，将 SDK 发往本机模拟模型的完整图片与浏览器 JPEG 比对。另在失败、受阻、超时及已关页场景核对离线报告。 | 原图与实际请求图片 SHA-256 相等，本地遮盖未改变原图。失败现场有独立步骤及图片，无法取图时保留原因。模拟接收端不代表外部模型服务已验收。 |
| AC-010、011、012 | 按实际控件标签把 P1 的 `Select send time` 改为 `Select Send time`。分别模拟同意核对定时回执和暂不补探过去日期，再次打开同一评审。 | 初稿和证据仍可查阅。只执行同意的回执核对，过去日期保留待验，重复打开已答复项没有新动作。业务预期冲突、阻塞和取证不足另有定向回归。 |

正常入口联合样例的结果为 6 次 SDK 图像定位调用和 2 次页面自然业务 POST。无缺口的评审与已答复的重入均无新请求。独立读者使用主 Skill、已有交接和评审稿，正确区分了引用、实际抵达、新分支和暂缓项。

生成报告均来自通用阶段报告入口。当前验证没有运行私有业务系统、执行真实提交或发布到全局安装目录。另一次大范围 Python 回归在 35 分钟限时内没有结束，曾出现一次失败标记，未产出完整摘要。包含可见窗口归属、报告恢复和基线的 14 项定向重跑均通过，不能据此认定全仓通过。

## Skill 变更记录

- execution-report　[变更索引](../../skills/execution-report/change-records/index.md) · [分类记录](../../skills/execution-report/change-records/categories) · [CR-20261207-101](../../skills/execution-report/change-records/entries/2026/2026-12/CR-20261207-101-web-exploration.md)
- explore　[变更索引](../../skills/explore/change-records/index.md) · [分类记录](../../skills/explore/change-records/categories) · [CR-20261207-102](../../skills/explore/change-records/entries/2026/2026-12/CR-20261207-102-web-exploration.md)
- review　[变更索引](../../skills/review/change-records/index.md) · [分类记录](../../skills/review/change-records/categories) · [CR-20261207-103](../../skills/review/change-records/entries/2026/2026-12/CR-20261207-103-web-exploration.md)
- ui-test　[变更索引](../../skills/ui-test/change-records/index.md) · [分类记录](../../skills/ui-test/change-records/categories) · [CR-20261207-104](../../skills/ui-test/change-records/entries/2026/2026-12/CR-20261207-104-web-exploration.md)
