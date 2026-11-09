# Super Agent 能力矩阵（2026-11-10）

## 版本

- Agent：V0.10.41
- App：2.4.9
- Engine：V2.4.1
- 能力：53 features / 80 tools
- 测试：Agent 98 PASS；App Agent 9 PASS；确定性评测 22/22；真实 v2 质量评测 5/5

## 核心能力

| 领域 | 能力 | 证据 |
|---|---|---|
| 文件 | 读写/编辑/复制/移动/删除/目录/路径/列表 | Agent 测试、22/22 评测 |
| Git | status/diff/log/branches/show/add/commit | 临时仓库测试 |
| Shell | 后台 shell、持久交互 shell、列表/发送/读取/关闭 | 交互 shell 测试 |
| 浏览器 | navigate/click/type/press/scroll/read/html/select/wait/upload/download | 本地 HTTP 下载测试 |
| 网络 | HTTP 请求、搜索、抓取 | 22/22 评测 |
| MCP | tools/resources/prompts、缓存、Sampling、Elicitation | 真实 MCP 服务端 E2E |
| Office/PDF | docx/xlsx/pptx/pdf/媒体元数据 | 工具测试 |
| 数据 | JSON/CSV/YAML/SQLite/归档 | Agent 测试、22/22 评测 |
| 桌面 | 截图、剪贴板、进程、系统信息 | 工具测试 |
| 子 Agent | 4 子 Agent、并行委派、工具型子 Agent | 真实 v2 四路并行 4/4 |
| 状态 | 记忆、检查点续跑、历史回放 | 续跑/回放 E2E |
| 质量 | 写门禁、自动重试、复核判定、严格输出 | 写任务/负向门禁测试 |
| App | 能力清单、统计、工具明细、预览、下载 MIME、通知、并发会话 | App E2E 8/8、512 并发 |

## 关键优化

- 只读 spec 裁剪：78→58，实测 token 25026→19401（-22.5%）。
- 写门禁只读误判修复：只对写意图任务启用。
- 重复编辑幂等：new_text 已存在时跳过，防止后缀叠加。
- 复核门禁：明确负向结论才阻断。
- App 2.4.3：request_queue_size=256，64/128/256/512 会话并发通过。
- 缓存路径归一化 + 短文件命中修复（真实 v2 cache_hits=6（多文件压测））

MCP Sampling/Elicitation：真实服务端验收；App 2.4.11 支持交互式 accept/decline；CLI 默认安全拒绝。

## 已知缺口

- 图片理解/OCR、音频转写：仅元数据，无内容识别。
- 定时任务：未实现调度器。
- MCP Elicitation 交互式表单/批准：目前安全拒绝，仅提示。
- 交互 Shell 会话在 App 中的实时面板：未实现。
- 1024 会话并发：943/1024，81 个连接被拒；稳定上限 512。
- 真实全链路质量：多次 coverage=0/answer_ready=false，成本窗口未结算。

## 结论

Super Agent 已覆盖 DSH 的核心工具、MCP、子 Agent、质量门禁与 App 工作台能力；
剩余缺口集中在多模态理解、调度器、交互式 Elicitation 与超高并发。
