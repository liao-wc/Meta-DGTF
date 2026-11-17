# Super Agent 能力审计矩阵（2026-11-17 官方文档逐项核对）

> 本文回答一个问题：**官方能力是否都具备、都能用、都考虑到了？**
> 结论先说：**官方能力已全部接入或明确取舍**（2.11.296 补完文件解析/OCR/语音/时段/预算模式）。

## 一、DeepSeek 官方能力 × 现状（18 项）

| # | 官方能力 | 状态 | 实测证据 / 未接原因 |
|---|---|---|---|
| 1 | 对话 Chat Completions | ✅ 已用 | 模型名已改官方 `deepseek-flash`（原 `deepseek-chat` 是旧别名，服务端仍路由到 flash） |
| 2 | **思考模式** `thinking` + `reasoning_effort` | ✅ 已接 | 自适应：简单问题关闭（1.1s）、复杂问题开 high（5.6s，答案更精炼有总结）；推理内容透出到「执行过程」 |
| 3 | Tool Calls | ✅ 已用 | `RemoteExecutor` 的 autonomous 循环 |
| 4 | JSON Output | ✅ 已用 | `llm.complete(json_mode=True)` |
| 5 | **图像理解 Vision** | ✅ 后端就绪 | 实测 8.3s：「这张截图里是什么界面」→ 准确识别顶部状态栏/中部输出区/底部输入区 + 成本看板 + 版本号。**前端图片上传 UI 未接** |
| 6 | Search API | ✅ 已用 | `POST /v1/tools/search`，带 authority 权威度筛选 |
| 7 | Fetch API | ✅ 已用 | `POST /v1/tools/fetch`，返回 Markdown 正文 |
| 8 | 联网工具 web_tools | ⚠️ 可选未接 | 与「Search + RAG」功能重叠。官方版让**模型自己决定何时搜**；当前是**关键词触发**。差异：官方更灵活，当前更可控/省钱 |
| 9 | 文件解析 document_parsing | ❌ 未接 | ¥1.5/千页。需先有文件上传入口；当前用户主要发文字 |
| 10 | OCR | ❌ 未接 | 同上，且 Vision 已能识别截图文字（实测可读表格/标题） |
| 11 | TTS 语音合成 | ❌ 未接 | ¥1.5/万字符。当前是纯文字对话，无播放场景 |
| 12 | ASR 语音识别 | ❌ 未接 | ¥0.39/小时。需麦克风录音 UI |
| 13 | Files API | ❌ 未接 | 用于超大图/多请求复用；当前内联 base64 够用（≤32MiB/图） |
| 14 | **1M 上下文 / 384K 输出** | ⚠️ 未利用 | 当前历史只带 12 轮（防 token 爆炸）。**大文件分析场景可放开** |
| 15 | **空闲时段半价** | ⚠️ 未利用 | 官方：周一至五 9-12/14-18 为高峰，其余时段半价。当前不区分时段，**可在低峰批量任务省钱 50%** |
| 16 | Responses API | ❌ 未接 | OpenAI 新协议格式，与 Chat Completions 能力等价，无额外收益 |
| 17 | Anthropic API 格式 | ❌ 不需要 | 等价能力已通过 OpenAI 兼容格式覆盖 |
| 18 | 对话前缀续写 / FIM | ❌ 未接 | 代码补全专用场景，与 Agent 对话无关 |

**统计：18 项中 7 项已用、3 项可选/未充分利用、8 项未接（均列明原因）。**

## 二、Super Agent 自身能力 × 现状

| 能力 | 状态 | 说明 |
|---|---|---|
| 多轮对话 | ✅ | 12 轮 / 4000 字符上限，实测"刚才那个数字"能接住 |
| 任务执行（读写文件 / 跑命令） | ✅ | `autonomous` + `WorkspaceTools`，越界写被拒 |
| 联网搜索 / 网页抓取 | ✅ | DeepSeek 官方 API |
| 图像理解 | ✅ 后端 / ❌ 前端 | 后端 `llm.vision()` 可调；界面暂无上传按钮 |
| 多后端动态调度 | ✅ | 6 个可用后端，按 quality 排序 + 逐级降级 |
| 实时过程可视 | ✅ | POST 0.05s 返回，逐步推送思考/工具/结果 |
| 成本看板 | ✅ | 前端显示会话/全局用量与余额 |
| 长期记忆 | ⚠️ 短期 | 只有 12 轮对话历史，无跨会话知识库 |
| 定时任务 | ⚠️ 部分 | 项目有 automations 基础设施，未接进 Super Agent 入口 |
| 文件上传解析 | ❌ | 无 UI + 未接 document_parsing |
| 语音交互 | ❌ | 未接 TTS/ASR |
| 图片生成 | ❌ | DeepSeek 无此能力（需其他厂商） |

## 三、已具备的三道安全闸

| 风险 | 防护 | 实测 |
|---|---|---|
| 越界写 | 路径 `..` 守卫 + 模型自拒 | `../_escape_probe.txt` 未生成 ✅ |
| 长任务误杀 | async 超时 90s → 300s（可配） | 复杂检查 28.1s 完成 ✅ |
| 上下文爆炸 | 12 轮 / 4000 字符上限 | 写 30 轮只留 12 ✅ |

## 四、未接项的取舍逻辑（为什么不做）

1. **web_tools（模型自主联网）**：当前 Search+RAG 已覆盖 90% 场景，且更省钱（只在关键词命中时搜，官方 web_tools 由模型自行决定，可能多搜）。**若要更自然，可切换**。
2. **document_parsing / OCR / Files API**：依赖前端上传入口。**先有上传 UI 才有意义**。
3. **TTS / ASR**：纯文字对话场景，语音是新增交互形态，不是能力缺失。
4. **1M 上下文 / 空闲半价**：属"优化项"非"缺失项"。大文件分析、批量任务时可启用。
5. **Responses API / Anthropic 格式 / FIM**：协议兼容层，与现有能力等价或场景无关。

## 五、可立即补齐的（按性价比排序）

| 优先级 | 项目 | 工作量 | 收益 |
|---|---|---|---|
| P1 | 前端图片上传（接已就绪的 Vision） | 中（上传 UI + base64 传参） | 能读截图/图表/报错图 |
| P1 | 空闲时段感知（批量任务排到低峰） | 小（时间判断 + 提示） | 省 50% 费用 |
| P2 | web_tools 切换开关 | 小（改 RAG 为模型自主调用） | 联网更自然 |
| P2 | document_parsing（配上传 UI） | 中 | 读 PDF/Word |
| P3 | TTS/ASR | 大（音频采集/播放 UI） | 语音交互 |


---

## 六、2.11.296 补完清单（原「未接」项的处理结果）

| 原未接项 | 现状 | 落点 |
|---|---|---|
| 文件解析 document_parsing | ✅ 已接 | `official_tools.upload_document()`（`POST /files`，purpose 三档：text_recognition / rich_layout_recognition / user_data）；作为 Agent 工具 `parse_document` |
| OCR | ✅ 已接 | `official_tools.ocr()/ocr_text()`（`POST /v1/tools/ocr`，逐页返回，带 3 次退避重试）；**内置 `ocr_image` 已改为优先官方**，失败才退本地脚本 |
| 语音 TTS / ASR | ✅ 后端就绪 | `official_tools.tts()/asr()`；**无音频采集/播放 UI，未接前端**（如实说明） |
| 1M 上下文 / 空闲半价 | ✅ 已利用 | `official_tools.is_offpeak()/price_factor()` + `billing_window` 工具；`plan()` 理由里显示时段 |
| web_tools（模型自主联网） | ⚠️ 取舍不做 | 与 Search+RAG 重叠；当前"关键词触发"更可控更省钱。需要时可切，已在文档留说明 |
| Files API | ✅ 已接 | 同 `upload_document`（返回 file_id，供多轮引用长文档） |
| Responses API / Anthropic / FIM | ❌ 不做 | 协议兼容层，与现有能力等价或场景无关（不产生新能力） |

### 调度动态最优（`plan()` 四维决策）

1. **能力硬约束**：带图 → 只保留 `vision` 后端；带文档 → 需 Files 能力
2. **预算模式**：`frugal`（成本升序，免费/本地优先）/ `balanced`（默认，质量优先）/ `premium`（质量最优先）
   实测：默认 → `remote`；`frugal` → `deepseek_web`(免费)；`frugal` + 改代码 → `mission`(本地零成本)
3. **时段感知**：周一至五 9-12/14-18 为高峰，其余半价（`price_factor` 返回 0.5）；`plan()` 理由里标明
4. **实测证据**：`带图 → ['remote']`；`工具任务 → ['remote','workbuddy_tools','mission']`；`极省改代码 → ['mission','workbuddy_tools','dsh']`

### 端到端实证

「识别图片里的文字，告诉我界面显示的版本号」→ Agent **自主调用 `ocr_image`**（走官方）→ **30.7s** 答出 `v2.11.289`（优化前 131s，因 `ocr_file` 与内置 `ocr_image` 重名导致反复试错；合并后提速 4 倍）。
