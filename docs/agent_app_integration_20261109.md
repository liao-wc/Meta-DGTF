# Meta-DGTF-Agent 接入 App（2026-11-09）

## 结论

App 2.4.1 已把 DGTF-Agent 作为 App 后端服务接入：

~~~text
输入框旁按钮：DGTF-Agent
Agent 面板按钮：DGTF-Agent 配置
结果位置：App 对话展开页内
独立控制台：不再提供
~~~

后端接口：

~~~text
GET  /api/agent/team/health
GET  /api/agent/config
POST /api/agent/config
POST /api/agent/team/run
POST /api/agent/autonomous/stream
POST /api/agent/autonomous/cancel
GET  /api/agent/sessions
GET  /api/agent/sessions/<id>
GET  /api/agent/sessions/<id>/trace
~~~

## 交互

1. 点输入框旁的 Super Agent 按钮，按钮选中（高亮）。
2. 输入任务/问题。
3. 按回车 / 发送键运行，App 展开对话页。
4. Super Agent：V2 四层状态机总控 + 0/1/both/all 四个子 Agent；每个子 Agent 独立 LLM 工具循环，过程（阶段/工具调用/工具结果/最后答案）实时流入对话页。
   - 同一会话连续发送会携带最近历史（多轮）。
   - 运行中可点「停止 Agent」取消。
5. 只有 Super Agent 一个模式，不再暴露 team 模式。
6. 结果直接显示：
   - 阶段进度（0/1/both/all）
   - 工具调用与工具结果
   - 最终答案
   - 完整 JSON（team 模式）
7. Agent 面板 → DGTF-Agent 配置：
   - 会话选择：新会话 / 历史会话恢复
   - 长会话：旧轮次自动压缩成 memory 摘要，最近 8 轮保留
   - 载入历史：把最近一次运行过程回放到对话页
   - 模式：Super Agent（唯一）
   - dry / v2 后端
   - 权限 read-only / workspace-write / danger-full-access / approval
   - 最大步数
   - 会话历史选择/新会话
   - team 轮次 1–6
   - token 上限
   - 墙钟上限（秒）

不打开独立页面、不另开控制台。

## 隔离边界

~~~text
App 现有 V1 任务链：不动
dgtf_engine 主 V2 调度：不动
scheduler.v2.enabled：仍为 false
execution_plane：仍为 off
~~~

Agent 代码位于根目录：

~~~text
meta_dgtf_agent/
~~~

v2 后端走独立子进程：

~~~text
App
→ dgtf_app/agent_console.py
→ meta_dgtf_agent/autonomous_runner.py（自主模式）
→ meta_dgtf_agent/_engine/dgtf_v2（独立 V2 运行时）
→ V2LLM
→ V2 四层状态机 + LLM 工具循环

team 模式：
→ meta_dgtf_agent/v2_team_runner.py → StatefulChainTeam
~~~

这样避免 App 进程与主 dgtf_v2 的模块缓存冲突，也不把 V2 execution plane 接管回主链。

## 成本与安全

- 默认 dry 后端；v2 需显式选择。
- App 桥接默认单次上限：
  - DGTF_AGENT_MAX_TOKENS=80000
  - DGTF_AGENT_MAX_WALL=300
- v2 子进程上限为 max_wall + 180s 外部超时。
- v2 调用串行化。
- 沿用 App 的访问口令 / Origin / CSRF 鉴权。
- 前端 API 对 /api/agent/team/run 使用 300s 超时。
- 不读取密钥值，只检查本机 .env 是否配置。

## 验证记录

### 单元

~~~text
python -m unittest dgtf_app.test_agent_console -v
5 tests OK
~~~

### App 入口

~~~text
GET /api/health             200
GET /api/agent/team/health  200 version=V0.10.44
GET /api/agent/config       200
GET /                       200 含 pill-dgtf-agent 与 dgtf-agent-config-btn
~~~

### dry autonomous

~~~text
POST /api/agent/autonomous/stream {backend: dry}
→ NDJSON 事件流
→ start / phase / tool_call / tool_result / text / final / done
→ 阶段 0/1/both/all 全部出现
→ 工具 list_files / read_file 可见
→ status done
~~~

### dry team

~~~text
POST /api/agent/team/run {backend: dry, rounds: 2}
→ status done
→ chain_order 0 / 1 / 0 / 1
→ steps 4
~~~

### 真实 v2 autonomous

~~~text
autonomous_runner --backend v2 --permission workspace-write
任务：读取 README.md，用一句话告诉我这个项目当前版本和用途
→ 四层状态机全部执行
→ 工具调用：list_files / read_file / run_shell
→ 最终答案：V2.4.1 / 单文件四层螺旋推理引擎 + 本地 Web 工作台
→ 事件 50 条
→ 约 32751 tokens（单次上限内；实际成本以模型计费为准）
~~~

## 会话历史回放

~~~text
GET /api/agent/sessions/<id>/trace
→ 最近一次事件流
→ App「载入历史」按钮回放阶段/工具/最终答案
~~~

## App 最终答案 Markdown

支持标题、粗体、行内代码、代码块、列表、引用、分隔线和 GFM 表格。


Super Agent 最终答案在 App 内用 Markdown 渲染，并提供「复制答案」按钮。

## App 附件接入 Super Agent

~~~text
回形针导入文件 → dgtf_app/anchors/<file>
→ 选中 Super Agent 发送
→ 任务自动附加【App 附件】路径列表
→ Agent 可用 read_file / read_docx / read_xlsx / read_pptx 读取
~~~

## MCP 真实文件服务

真实 v2 任务已实际调用 mcp__fs__read_file / list_files；all 层答案为空或为过程描述时触发 repair，基于工具证据重生成，最终答案 2.4.1。证据 docs/mcp_filesystem_super_agent_e2e_latest.json。

configs/mcp_filesystem.json 启动 scripts/mcp_fs_server.py，提供只读 list_files/read_file，过滤 .git/.env/凭据。App 测试 MCP 实测 6 tools。

## MCP 连通性测试

App 配置 →「测试 MCP」→ POST /api/agent/mcp/test → 启动 MCP server、列出工具、自动关闭。

## 产物下载

Super Agent 变更文件在 App 对话页显示为链接，可经 /api/agent/file?path=... 下载；.env/密钥/路径穿越被拒绝。

## 轨迹导出

Super Agent 配置 →「导出轨迹」→ 下载最近一次运行事件 JSON。

parallel_delegate：并发工具型子 Agent（最多 4，支持 timeout_seconds 与单次重试）；真实 v2 并发 3 个子 Agent（calls=3/tokens=9831）与 4 路并发（calls=4/tokens=13352）均已通过，证据 docs/parallel_delegate_e2e_latest.json、docs/parallel_delegate_4_e2e_latest.json。delegate_task：把独立子任务交给可调用工具的子 Agent；parallel_research：最多 6 个并行研究子 Agent（不执行工具）。

## 并发会话

scripts/agent_concurrency_e2e.py --sessions N：N 个 App Super Agent dry 会话并发（2/4/8/16/32/64/128/256/512 实测通过；1024 有 81 个连接被拒），各自 19 个事件、done=true，互不串流；16 会话总墙钟约 1.24s，峰值 RSS 约 166MB，CPU 约 0.23s；32 会话约 2.22s，RSS 约 167MB，CPU 约 0.64s；64/128/256/512 会话均全部通过（request_queue_size=256）；1024 会话 943/1024，稳定上限取 512。

## 持久终端

App 2.4.36：interactive_shell.py，多会话 PowerShell API；真实 open/send/read/close，persistent-ok PASS。App 面板 UI 已恢复：交互按钮/输出/输入/发送/关闭；UI E2E PASS。

## 单次终端

App 2.4.35：/api/agent/shell-exec，单次 PowerShell 命令，工作区根目录；实测 Write-Output shell-ok → exit=0。

## OCR/ASR 准确率

合成样本：OCR 3/3 精确（中英），ASR 1/3 精确；低置信度案例误识别明显；transcribe_audio 已返回 low_confidence（阈值0.5）。证据 docs/agent_ocr_asr_accuracy_latest.json。

## 音频转写

Agent V0.10.42：transcribe_audio（System.Speech，WAV/en-US/zh-CN）。App 2.4.34 能力清单 54/81；真实 v2 任务识别 Tell all agent this is a test，status=done / 26117 tokens。

## OCR

Agent V0.10.41：ocr_image（Windows.Media.Ocr）。App 2.4.33 能力清单 53/80；真实 v2 任务识别 HELLO OCR 123，status=done / 25593 tokens。

## 1024 会话队列

同时连接 1024 未稳定（512 稳定）；改为客户端队列 128 workers 后，1024/1024 会话完成，wall 65.99s。证据 docs/agent_concurrency_queue_latest.json。

## 会话删除

App 2.4.49/2.4.50：delete_session API 删除 session/trace/checkpoint；App「删除会话」按钮；历史会话下拉改同步 XHR 后可见。删除 API 已验证；删除 UI 通过 textContent 验证 PASS（Selenium .text 曾误读）。

## 成本估算

App 2.4.19：配置 price_cny_per_m；/api/agent/stats 返回 cost_cny；统计面板显示 cost≈￥x（单价 y/M）；真实 v2 运行 17777 tokens，单价 1/M → cost 0.0178；recent 单次 cost 同步显示；cost_trend 按天输出（11-10 ￥0.0178）+ ASCII 柱状图；统计洞察 done_rate/avg_tokens/avg_calls/top_cache_tool + active_days/best_day/cost_per_done + blocked_rate/error_rate + health_score/health_label + cache_trend 已接入（11-10 7/39 0.179）+ ASCII 柱状图；统计支持 CSV 导出接口 /api/agent/stats.csv（day/session/status/tokens/cost/task），实测 21 行、下载头正确；Edge headless 点击导出真实下载 super-agent-stats.csv（1159 bytes / 8 列表头）PASS。

## 定时任务

App 2.4.12：定时任务 JSON 存储 + 后台 5s daemon；新增/查看/删除；默认 dry/read-only；输出写 dgtf_memory/agent_schedule_runs。并发上限 3，记录 last_status/last_run_file；4 个同时到期任务实测前 3 个同秒执行、第 4 个 5s 后执行，全部 done；错过补偿 missed_runs=2 且补跑一次 done；每日模式 daily HH:MM、cron */5 * * * *、tz_offset 0/480 计算 next_run 验证 PASS；App 输入支持 每N分钟/每小时/每天 HH:MM；真实 UI E2E：每5分钟 → interval=300 PASS。非 dry/read-only 定时任务默认拒绝，需显式 allow_unsafe。

## 失败任务重试

App 2.4.10：Super Agent 最终状态非 done 时显示「重试本次任务」，复用最近任务与当前配置。

## MCP Elicitation 提示

App 2.4.9：MCP 服务端 elicitation 请求在 runlog 显示请求内容与「已自动拒绝」状态，并触发浏览器通知。

## 下载内容预览

App 2.4.4-2.4.8：changed 中下载显示 MIME 图标、大小、类型与复制路径按钮；文本文件显示「查看内容」；二进制显示打开提示，最多 4000 字符，可展开/收起。

## Git 概览

App 配置 →「Git」→ GET /api/agent/git：返回工作区 git status（最多 200 行）与最近 5 条提交；只读。

## 能力清单

App 配置 →「能力」→ GET /api/agent/capabilities：4 子 Agent、54 项功能、81 个工具。

## 后台运行状态

App 配置 →「运行中」→ GET /api/agent/active：返回当前 Super Agent 子进程的 key/pid/running，active 数量为 0 表示空闲。

## 运行统计

App 配置 →「统计」→ GET /api/agent/stats：最近 50 次运行的 done/blocked/tokens/calls/cache_hits/cache_rate/cache_by_tool 与最近任务列表。真实 App MCP 任务 2.4.1 已验证（docs/cache_report_e2e_latest.json）。max_chars 归一后真实任务 cache_hits=2，cache_by_tool={"mcp__fs__read_file":2}（docs/mcp_cache_normalized_e2e_latest.json）。证据复用提示后同类任务 calls=5/cache_hits=2/tokens=19357，三阶段读取（docs/evidence_reuse_e2e_latest.json）。

## 变更图片/视频预览

Super Agent 变更文件为 png/jpg/webp/gif 时内联图片；mp4/webm/ogg 时内联视频播放器。

Super Agent 变更文件为 png/jpg/webp/gif 时，App 对话页直接内联预览（GET /api/agent/file）。桌面截图实测 69451 bytes。

## 工具调用明细

Super Agent 完成时，对话页提供「导出工具明细」，下载本次 tool_call/tool_result（含 phase、args、ok、cached、output）JSON。

## 写任务可靠性

写意图任务若没有任何文件变更，done 强制 blocked/warning=write_not_executed，避免假成功。

严格输出任务（只回答/只输出）会触发答案格式修复；真实替换用例最终仅输出 ok，复核通过，tokens 20180（docs/strict_output_e2e_latest.json）。

写后读取验证会触发 StepResult.stop，状态机跳过剩余层；真实替换用例只跑 0/1 层，tokens 20269（docs/write_early_stop_e2e_latest.json）。

写意图任务自动提升 max_tool_steps>=2；写操作后清空读缓存，避免用旧内容重复编辑。真实替换用例只编辑一次，内容正确（docs/file_edit_e2e_latest.json）。

## 复核门禁

当最终复核包含未完成/未执行/证据不足等结论时，done 事件强制 ok=false/status=blocked，最终答案追加[复核未通过]，避免假成功。真实文件替换未执行用例已验证（docs/review_gate_e2e_latest.json）。

## 浏览器通知

Super Agent 配置 →「通知」开启后，完成/需要审批时用浏览器 Notification API 提醒；状态保存在 localStorage。

## 真实 v2 质量评测

scripts/super_agent_llm_eval.py 跑 2 个真实 v2 用例：算术 3+3=6、MCP 读取 README 版本 2.4.1；结果 2/2 PASS，证据 docs/super_agent_llm_eval_latest.json。真实文件写入单独验证：docs/file_write_e2e_latest.json。

## 能力评测集

scripts/super_agent_eval.py 覆盖文件/结构化写/归档/SQLite/音频/视频/浏览器 HTML/下载/PDF/YAML/Git/差异/HTTP/截图/图像/MCP/App 桥接，最近结果 23/23 PASS，证据 docs/super_agent_eval_latest.json。

## 检查点续跑

真实 v2 验收：首轮在检查点写入后终止，次轮 --resume 从 1 层继续，未重复 0 层，最终答案正确。证据 docs/super_agent_resume_e2e_latest.json。

App 路径验收：/api/agent/autonomous/stream resume=true 从检查点恢复，事件数 5，final=3+3 等于 6，完成后删除检查点。证据 docs/super_agent_app_resume_e2e_latest.json。

App「继续上次」按钮 E2E：选择会话→点击按钮→final=3+3 等于 6，calls=1，tokens=292，检查点删除，3/3 PASS。证据 docs/super_agent_resume_ui_e2e_latest.json。

Super Agent 每个会话在 dgtf_memory/agent_console/checkpoints/<sid>.json 保存状态机检查点；App「继续上次」以 resume=true 重启同一会话。

## 会话历史回放 E2E

~~~text
选中历史会话 → 载入历史
→ App 对话页显示「Super Agent · 历史运行」
→ 阶段 0 / 工具 list_files / read_file
→ 新会话清空
→ 3/3 PASS
~~~

证据：docs/agent_history_e2e_latest.json / docs/agent_history_e2e_20261109.png
可复跑：python scripts/agent_history_e2e.py

## 独立验收

- 主仓集成提交 00a2796（当前已是祖先）。
- app-chain 独立验收 task-4：5/5 PASS；task-11：6/6 PASS（自主流/UI/配置/无控制台/V1/测试）。
- gates 独立验收 task-6 / task-8：fidelity gate 395 PASS / 0 FAIL / ok=true，工作树精确还原。
- task-8 对应 HEAD 4aa14fe；当前 UI 选中模式提交为 31584a4，App 健康报当前 HEAD。
- 对话框内接入 Edge 无头 E2E：8/8 PASS（按钮选中 / 输入后发送 / 对话页输出 / 工具事件可见 / 配置默认折叠 / 点击配置按钮展开 / 无独立控制台入口）。

### 对话框 UI E2E

~~~text
composer_button          PASS
panel_config_button      PASS
no_separate_console      PASS
mode_selected            PASS（点选 DGTF-Agent 后按钮 on）
dialog_output            PASS（自主流阶段/工具/最终答案进入 runlog-body）
tool_event_visible       PASS（list_files/read_file 工具事件可见）
config_collapsed         PASS（配置框默认 display:none）
config_box               PASS（点配置按钮后才展开）
~~~

测试产物：docs/agent_dialog_e2e_latest.json / docs/agent_dialog_e2e_20261109.png。
可复跑脚本：python scripts/agent_dialog_e2e.py（默认写 _audit_tmp；--write-docs 才写 docs）。

## Agent 引擎快照同步

App 的 v2 后端使用隔离快照：

~~~bash
python scripts/sync_agent_engine_snapshot.py --check
python scripts/sync_agent_engine_snapshot.py
~~~

源头默认是 Agent 仓的 dgtf_engine/dgtf_v2；同步只复制非 tests_*.py 的源码，不触碰主仓 dgtf_engine。

## 审批 UI E2E

~~~text
Super Agent + v2 + permission=approval
任务：写 _audit_tmp/approval_ui_e2e.txt
→ 对话页出现 3 次审批按钮
→ 点击批准
→ 文件创建成功，内容 approved
→ 4/4 PASS
~~~

证据：docs/agent_approval_e2e_latest.json / docs/agent_approval_e2e_20261109.png
可复跑：python scripts/agent_approval_e2e.py（会调用真实 v2，产生成本）

## 已知限制

- App 自主 Agent 使用流式请求；team 模式仍是同步请求。
- App 端真实 v2 自主流已实测：27 条事件、calls 5、tokens 6025、11.8s、status done。
- 写/编辑工具会回传 changed 清单与 unified diff，App 对话页显示变更文件和 diff。
- 一次返回多个 list_files/read_file/search_text 调用时并行执行，结果顺序不变。
- run_shell background=true 启动后台任务，shell_output 轮询输出，shell_stop 停止。
- MCP 额外暴露 resources_list / resource_read / prompts_list / prompt_get。
- instructions 自定义指令会拼入四子 Agent 系统提示；parallel_delegate 超时/单任务失败隔离；list_shell_jobs 后台任务状态；browser_press/browser_scroll 浏览器按键滚动；diff_files 文件差异；http_request HTTP(S) 请求；process_list 进程列表；system_info 系统信息；clipboard_read/clipboard_write 剪贴板；screenshot 桌面截图（1536x864 实测）；create_archive 打包 zip；sqlite_query 只读 SQLite 查询；read_yaml/write_yaml YAML 读写；read_video MP4 元数据；read_audio WAV 音频元数据；read_image 图像格式/尺寸元数据；list_archive/extract_archive 压缩包处理；remember/recall/forget 长期记忆（去重/遗忘）；search_memory/read_memory 读取历史会话；run_skill 执行 skill/run.py；run_python 在工作区执行代码；copy_file/move_file/make_dir 文件操作；list_skills/read_skill 从 dgtf_memory/agent_skills 读取技能；App 配置有「技能」按钮和 /api/agent/skills 列表；read_csv/write_csv/read_json/write_json；write_docx / write_xlsx / write_pptx / write_pdf 生成 Office/PDF；read_docx / read_xlsx / read_pptx / read_pdf 使用标准库解析文本。
- 写/编辑前保存备份，App 结束时可点「撤销文件变更」。
- MCP 外部工具在 approval 权限下同样需要审批。
- browser_screenshot 返回 data:image/png 并在 App 对话页直接显示。
- App 运行头显示 backend/model/permission；结束时显示 calls/tokens/status。
- MCP：配置 mcp_config JSON 后，Super Agent 启动 stdio MCP server，工具名 mcp__server__tool；真实 v2 已用 mock MCP 验证。
- 完成前追加最终复核事件，显示在 App 对话页。
- browser_read 已用无头 Edge 实测：读取 example.com 渲染正文成功。
- browser_navigate/click/type 已用 data URL 实测：点击按钮后正文从 init 变为 clicked。
- 真实 v2 文件写入/编辑已实测：write_file → edit_file → read_file，文件内容 alpha→gamma，工具事件 64 条；单次 token 预算需按任务调高。
- 真实 v2 联网搜索已实测：web_search 调 DeepSeek 搜索，返回官方 API Docs/新闻等来源 URL，并继续 fetch_url 读取原文。
- 自主 Agent 默认 dry，真实 v2 会产生 LLM 成本。
- 自主模式已支持停止按钮、会话历史；失败/阻塞时可点「重试 Super Agent」。
- 恢复运行尚未做 UI。
- 工具参数 JSON 非法时，Super Agent 自动重试一次；仍失败则记录错误，不破坏主链。
- 工具权限仅限工作区与基础命令；尚无工具审批 UI。
- 尚未达到 DSH 的完整多轮会话、审批 UI、浏览器自动化与全量工具生态。
- 状态机无张力时会跳过 both/all，这是 V1 式门控行为，不是失败。
- 控制台不接管 App 原有 V1 任务链，也不改写 App 任务产物。
- 不在本接入中自动发版或 push。