# Meta-DGTF-Agent（V0.12.0 Super Agent（独立 V2 主链错误传播 + 修复增量统计 + 修复前后字数 + 复核判定/字数 + token预算复核 + 复核修复统计 + 自动复核修复 + ASR 低置信度标记 + OCR 语言选项 + Windows OCR + 音频转写 + 短文件缓存修复 + 并发缓存锁 + 缓存路径归一化 + 只读 PDF 裁剪 + 浏览器 PDF + MCP Elicitation 交互 + 重复编辑幂等 + 只读工具裁剪 + MCP Elicitation + Sampling + 复核负向阻断测试 + 下载 MIME + 下载变更追踪 + 浏览器下载 + 复核门禁判定 + 浏览器 HTML + 浏览器上传 + 浏览器等待 + 写门禁修复 + Git 分支/Show + 写失败自动重试真测试 + 写失败自动重试 + 浏览器下拉选择 + 交互 Shell 列表 + Git 暂存/提交 + Git 只读 + 交互 Shell + YAML 读写 + 视频元数据 + 写任务无变更门禁 + 进程列表 + 严格输出格式 + 写后提前结束 + CSV headers + 创建压缩包 + 复核状态一致 + 写任务可靠 + 写后缓存失效 + 复核门禁 + SQLite 查询 + 证据复用提示 + 读缓存归一 + 音频元数据 + 浏览器按键/滚动 + 文件差异 + HTTP 请求 + 并行超时隔离 + 并行异常隔离 + 后台任务列表 + 系统信息 + 剪贴板 + 桌面截图 + 缓存命中统计 + MCP 只读缓存 + 并行子 Agent 超时/重试 + 并行工具型子 Agent + 工具型子 Agent + 图像元数据 + 过程答案识别修复 + 证据驱动答案修复 + 并行研究 + 检查点续跑 + 记忆去重/遗忘 + 压缩包工具 + 自定义指令 + 长期记忆 + 跨会话记忆 + run_skill + run_python + 复制/移动/目录 + 技能提示 + App 技能列表 + CSV/JSON + write_pdf + write_pptx + write_xlsx + write_docx + Reasoner 思考模式 + 推理模式 + 工具步数/复核开关 + find_files + MCP 审批 + 文件变更备份/回滚 + PDF 读取 + App 模型/统计显示 + pptx 读取 + 浏览器截图 + docx/xlsx 读取 + MCP resources/prompts + 后台 shell + 浏览器交互 + 最终复核 + 任务计划 + 长会话记忆 + 四子 Agent + 总控 + 审批 + diff））

## DGTF 完整架构（V0.12.0）

主入口（dispatch=true）走 `src/dgtf_arch/` 的 11 层：
哲学 / 符号方法 / 交互 / 编排 / oracle / 引擎 / 输出调度 /
发布前五段审计 / 产物发布 / 发布后验收 / 外部验证。

- 内核：`src/dgtf_v2_port/`（dgtf_v2 完整移植：133 模块 + V2.4.1 引擎快照）
- 文档：`docs/super_agent_architecture.md`
- 回滚：`DGTF_SA_ARCH=0`
- 旧链终态由 `dgtf_arch.wrap_terminal_run` 补 11 层信封（legacy）。

从 V2 完全体（commit 3a9241c）抽取的 Agent 认知内核。

当前版本：V0.12.0

后续版本：V0.10.56 → V0.10.57 → ……（SemVer 展示带 V）

## 快速开始

~~~bash
cd D:\Meta-DGTF-道生三阶模型-Agent
python -m unittest discover -s tests -v
python -m src --goal "如何理解创造与秩序的关系？"
python evals/run_eval.py
~~~

## 两种后端

dry-run：

~~~bash
python -m src --serve --port 8790
~~~

真实 V2：

~~~bash
set DGTF_ENV_ROOT=D:\Meta-DGTF-道生三阶模型
python -m src --serve --backend v2 --port 8790
~~~

浏览器：

~~~text
http://127.0.0.1:8790/
~~~

## 页面能力

~~~text
目标输入
四阶段灯 0 / 1 / both / all
异步 submit / 实时轮询
当前步骤灯变蓝
待审批列表：批准 / 拒绝
run / resume
report JSON
~~~

## 审批闭环

危险工具执行时：

~~~text
ToolStepExecutor
→ ApprovalStore.request
→ StepResult.requires_approval
→ AgentKernel status=blocked
→ job status=needs_approval
→ Web/API 显示待审批
→ approve
→ 用 checkpoint resume
~~~

接口：

~~~text
GET  /approvals?status=pending
GET  /approvals/<id>
POST /approvals/<id>/approve
POST /approvals/<id>/reject
~~~

客户端：

~~~python
from src.client import AgentClient
c = AgentClient("http://127.0.0.1:8790")
c.approvals()
c.decide("ap-...", True)
~~~

## HTTP

~~~text
GET  /health
GET  /report
GET  /jobs
GET  /jobs/<id>
GET  /approvals
POST /run
POST /resume
POST /jobs
POST /approvals/<id>/approve
POST /approvals/<id>/reject
~~~

## 四子 Agent + 总 Agent

~~~python
from src.team import HierarchicalTeam

team = HierarchicalTeam.create(
    {"0": ex0, "1": ex1, "both": ex_both, "all": ex_all},
    total_executor,
    ".agent_state/team",
)
out = team.run("问题")
print(out["total_done"], out["phase_done"])
~~~

状态机 checkpoint / resume：

~~~python
from src.team import StatefulChainTeam

team = StatefulChainTeam(executors, checkpoint_path=".agent_state/chain.json")
out1 = team.run("问题")          # max_steps 用尽时 blocked
out2 = team.run("问题", resume=True)
~~~

目标路线 / 子路线 / 父子帧：

~~~python
from src.team_state import TeamStateMachine

sm = TeamStateMachine(target_route=["0", "1", "both", "all"])
fid = sm.push_subroute(["0", "1"], "子路线")
sm.pop_subroute("结束")
print(sm.snapshot()["frames"])
~~~

V1 主链 + 状态机：

~~~python
from src.team import StatefulChainTeam

team = StatefulChainTeam({"0": ex0, "1": ex1,
                          "both": ex_both, "all": ex_all})
out = team.run("问题")
print(out["chain_order"], out["state_machine"]["executed"])
~~~

V1 主链式多 Agent：

~~~python
from src.team import V1ChainTeam

team = V1ChainTeam({"0": ex0, "1": ex1,
                    "both": ex_both, "all": ex_all})
out = team.run("问题")
print(out["chain_order"], out["total"]["status"])
~~~

同构多 Agent：

~~~python
from src.team import AgentTeam

agents = [("a", service_a), ("b", service_b)]
out = AgentTeam(agents, max_workers=2).run("问题")
print(out["done"], out["failed"])
~~~

## Super Agent

Super Agent = 总控（V2 四层状态机）+ 0/1/both/all 四个子 Agent。
每个子 Agent 独立 LLM 工具循环，共享 carry / 会话历史 / 工具权限。

## MCP 外部工具

通过 `--mcp-config` 读取 MCP servers JSON，启动 stdio MCP server，
把工具暴露为 `mcp__<server>__<tool>`，并额外提供 resources_list / resource_read / prompts_list / prompt_get。真实 v2 已用 mock MCP server 验证：
工具列表、调用、结果回传、最终复核全部通过。

## 通用自主 Agent

~~~python
from src.autonomous import run_autonomous
run_autonomous(task, llm, root, emit, permission="workspace-write")
~~~

- V2 四层状态机（policy=autonomous，强制四层）
- 每层 LLM tool-calling 循环
- 工具：list_files / find_files / read_file / write_file / edit_file / search_text / run_shell / shell_output / shell_stop / fetch_url / web_search / browser_navigate / browser_click / browser_type / browser_read / browser_screenshot / parallel_delegate 超时/异常隔离 / browser_download / browser_html / browser_upload / browser_wait / browser_select / list_interactive_shells / git_add/git_commit / git_status/git_diff/git_log / shell_open/send/read/close / list_shell_jobs / diff_files / http_request / process_list / system_info / clipboard_read / clipboard_write / screenshot / sqlite_query / create_archive / read_yaml / write_yaml / read_video / read_audio / read_image / list_archive / extract_archive / remember / recall / forget / search_memory / read_memory / run_skill / run_python / copy_file / move_file / make_dir / list_skills / read_skill / read_csv / write_csv / read_json / write_json / write_docx / write_xlsx / write_pptx / write_pdf / read_docx / read_xlsx / read_pptx / read_pdf / revert_file / update_plan
- 事件流：start / phase / text / tool_call / tool_result / final / done
- App 通过 /api/agent/autonomous/stream 流式显示在对话框内

## App 接入

本包已接入主项目 App 2.4.1：

~~~text
GET  /agent
GET  /api/agent/team/health
POST /api/agent/team/run
~~~

App 侧桥接：dgtf_app/agent_console.py。
v2 后端由 v2_team_runner.py 在独立子进程运行，避免与主 dgtf_v2 冲突。

## 当前模块

~~~text
src/
├─ kernel.py         AgentKernel（on_step / approval block）
├─ contracts.py      Agent 契约
├─ scheduler.py      AgentPlan / Budget
├─ state.py          AgentState + checkpoint
├─ guards.py         Guard
├─ memory.py         JsonlMemory
├─ runtime.py        ToolRegistry / DryRunExecutor
├─ executors.py      V2 / LLM / Tool
├─ approvals.py      人工审批队列
├─ composer.py       OutputComposer
├─ llm.py            OpenAI-compatible client
├─ sandbox.py        SafeToolRegistry / ToolPermissionPolicy
├─ v2_loader.py      真实 V2StandaloneLayerExecutor
├─ runtime_factory.py dry/v2 装配
├─ service.py        AgentService
├─ jobs.py           异步 Job
├─ server.py         HTTP + Web
├─ client.py         DSH/App 客户端
├─ team.py           V1链式 / 状态机 / 四子+总 / 同构\n├─ team_state.py     状态机 + 目标路线 + 子路线 + 父子帧
├─ synthesis.py      四子结果汇总 / 裁决
├─ synthesis.py      四子结果汇总 / 裁决\n├─ scripts/smoke_stateful_v2.py 真实 V2 状态机 smoke
├─ web/index.html    异步页面
├─ adapters/
├─ cli.py
└─ __main__.py
~~~

## 测试

~~~text
98 tests PASS
browser_html：PASS
browser_download：PASS（下载纳入 changed + MIME）
复核门禁正向不误判：PASS
复核负向阻断：PASS（fake LLM）
MCP sampling：PASS
MCP elicitation：PASS
MCP elicitation 交互接受：PASS
browser_pdf：PASS
只读裁剪含 browser_pdf 排除：PASS
缓存路径归一化：PASS
并发同 key 缓存锁：PASS
短文件缓存命中：PASS
Windows OCR：PASS
OCR 语言参数：PASS
Windows 音频转写：PASS
ASR 低置信度标记：PASS
自动复核修复：PASS
复核修复统计：PASS
token 预算阻断复核：PASS
复核判定/字数事件：PASS
修复前后字数对比：PASS
修复增量统计：PASS
独立 V2 主链：PASS
独立主链工作区工具：PASS
独立主链 LLM 适配：PASS
独立主链 LLM 模式：PASS
主链错误传播：PASS
只读 spec 裁剪 78→58：PASS
重复编辑幂等：PASS
browser_upload：PASS
browser_wait：PASS
git_branches / git_show：PASS
写门禁只读任务修复：PASS
写失败自动重试：PASS（fake LLM 触发写工具）
browser_select：PASS
list_interactive_shells：PASS
写任务无变更门禁：PASS
严格输出格式：PASS
写后提前结束：PASS
复核报告状态一致：PASS
复核门禁：PASS
写后缓存失效：PASS
证据复用提示：PASS
max_chars 读缓存：PASS
浏览器按键/滚动：PASS
缓存命中统计：PASS
并行超时/重试：PASS
工具证据修复：PASS
断点续跑：PASS
自定义指令：PASS
App 运行头/统计：PASS
pptx 读取：PASS
浏览器截图：PASS
MCP resources/prompts：PASS
后台 shell：PASS
并行只读工具：PASS
真实 v2 最终复核：PASS
任务计划事件：PASS
长会话摘要记忆：PASS
文件变更清单：PASS
App 自主流 E2E：8/8 PASS
App 接入：PASS（dry + 真实 V2）
真实 V2 团队多轮：PASS（2 轮 / 4 calls / 961 tokens）
团队评测：3/3 PASS
状态机 + 真实 V2：PASS（2 calls / 506 tokens）
dry-run evals：3/3 PASS
真实 V2 单层：PASS
真实 Agent + V2 四阶段：PASS
真实审批阻塞 / 批准 / resume：PASS
审批通过自动 resume：PASS
~~~

## 边界

~~~text
不是通用 Agent 产品
危险工具默认需要审批
不绕过人工确认
默认四阶段是 DGTF 认知骨架
dry-run 不是真实推理
真实 V2 需要 DGTF_ENV_ROOT 下的 API key
~~~