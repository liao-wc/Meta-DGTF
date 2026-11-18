# Full Autonomy · Round 1（2026-11-18）

目标：打开 Super Agent 全部权限/能力，动态不设限，模型自主选择，先接管项目，再扩展外部能力。

## 已实现

### 1. Full Access 路由
- oracle 新增 full 模式：
  - ctx.autonomy=full / takeover / unrestricted / open
  - 或 permission=full / danger-full-access
- full 模式自动提升：
  - permission=workspace-write
  - allow_web=true
  - allowed_tools=["*"]
- 动作/工具任务 → agent_loop，由模型自主选择工具；
- 纯对话仍 backend_chain，避免 golden 漂移；
- 研究任务仍可用 native，但不再被只读限制挡住 actions。

### 2. 全权限执行器
- executor_port：
  - permission=full / danger-full-access 映射到 workspace-write；
  - _state_to_ctx 透传 autonomy/allow_web/allowed_tools/actions 等。
- mission_worker：
  - _run_arch 把 full 配置注入 11 层 ctx；
  - 支持 autonomy、allow_web、allowed_tools、native_tools、actions、orchestration、max_steps/tool_steps/task_timeout。
- FULL_CONFIG：
  - autonomy=full、allow_web、allowed_tools=*、native_tools、orchestration=off（避免长链路卡死）、
    max_steps=8、max_tool_steps=8、task_timeout_s=900、max_tokens=60000。

### 3. 项目接管入口
- dgtf_super_agent/src/full_autonomy.py：
  - start_takeover(goal, project_root, ...)：创建 full 权限 mission；
  - status()：列出接管 mission。
- scripts/full_autonomy_takeover.py：CLI 启动/查看。
- App 新增 POST /api/super_agent/autonomy/takeover：
  - 传 goal / max_wall / start_worker，直接创建接管 mission。
- App run 白名单新增 permission/autonomy/full_access/allowed_tools/allow_web。

## 验证

- full 路由单测 3/3：
  - 工具任务 → agent_loop
  - 纯问答 → backend_chain
  - full mission 配置/权限/外部工具
  - permission=full 执行器别名
- SA 全量单测 **293/293 PASS（skipped=1）**
- fast_gate **37/37 PASS**
- App 自测 **495/0 PASS**

## 真实接管结果

### App HTTP full 接管成功
- run sa-eb94a9753f：engine=agent_loop，status=done，audit=warn，published=true，34.7s
- 真实动作：读取 README 第一行、git status、git rev-parse/log，并写入
  docs/reports/full_autonomy_takeover_r1.md（1478B）
- 回答：已完成。
- 证据：docs/reports/app_full_takeover_r2.json
- 报告：docs/reports/full_autonomy_takeover_r1.md

### 简单 full 工具任务
- run sa-b8e223f85f：读取 README 第一行，engine=agent_loop，8.6s，answer 18 chars。
- 证据：docs/reports/app_full_autonomy_r2.json

### mission 后台 full 链路闭环
- 修复后 mission-eab8292b21 成功：
  - route=0/1/2/3/4/5/6/7/8/9/10
  - tools=run_shell, git_status, list_files, read_file, write_file
  - result=接管摘要，写出 docs/reports/full_autonomy_takeover_r2.md（2826B）
- 之前失败的是旧 worker 的答案闭合缺失；lane fallback + route 修复后已闭环。

### App 默认 full
- agent_console 配置 permission=danger-full-access 时，App 请求默认带 autonomy=full；
- 实测无显式参数：
  - README 工具任务 → agent_loop，13.8s，answer 18 chars
  - 纯聊天「你好」→ backend_chain，0.8s，audit pass
- 证据：docs/reports/app_full_default_r3.json

## 外部能力实测
- run sa-218a9ce9c0：agent_loop、published=true、answer 1357 chars、54.4s
- 真实工具：web_search、fetch_url、run_shell、run_python、list_files
- 输出了官方链接与时间线；证据：docs/reports/app_full_external_r3.json

## 链接验证

- 最终验收 **38 PASS / 9 SKIP / 0 FAIL**
- App 自测 **495/0**
- SA 全量单测 **293/293**
- fast_gate **37/37**
- App HTTP full 工具链路：agent_loop、answer 18 chars、8.6s
- App HTTP full 接管链路：agent_loop、审计 warn、published、34.7s，写出接管报告

## 一shot 初始分类 + 运行时调整
- 调度入口先分类：answer / tools / research。
- answer 类直接由 SA 内核一次回答（不调工具）：日期 1.3s、寒暄 1.0s，audit pass。
- tools 类由 SA 内核四层工具循环执行：读取 README 6.3s，audit pass。
- 如果 answer 类回答“无法读取/没有工具”，内核不结束，自动转入运行时工具循环；仍失败才走动态升级/回退。
- 证据：docs/reports/app_one_shot_r8.json、app_dynamic_loop_r6.json、app_sa_core_r7.json

## 天人合一：SA 内核 = DGTFNativeRuntime
- sa_core 不再调用 run_autonomous/StatefulChainTeam；直接调用 dgtf_native.run_native。
- 一个 LayerScheduler + JumpStack + EML 状态机拥有整个 run。
- 工具/文件/web 是 native 运行内的操作（_tool_loop），不是第二套引擎。
- 入口分类 answer/tools/research；answer 一次 native 回答，tools 先工具操作再 native 闭合；失败才走外层动态回退。
- 实测：
  - 日期：engine=sa_core、class=answer、audit=pass、18.0s
  - 读取 README：engine=sa_core、class=tools、audit=pass
- 证据：docs/reports/app_native_core_r9.json

## 最终收口：工具也进入 native 运行
- sa_core 不再在 native 外层预跑工具；tool_ops.NativeToolExecutor 在 native 层 1 执行中完成工具操作，把证据写回层上下文。
- 一个 native LayerScheduler 拥有完整 run；工具不是第二套调度器。
- 已删除 full 模式下的 dynamic fallback 第二内核路径。
- 实测 app_unified_native_r10：
  - 日期 class=answer：engine=sa_core、native_control=layer_scheduler、audit=pass、21.9s、steps=5、budget 22557 tokens
  - 读取 README class=tools：engine=sa_core、native_control=layer_scheduler、audit=warn、答案正确
- 证据：docs/reports/app_unified_native_r10.json

## 纯问候/纯回答收口
- 发现“你好”被 native 四层跑成研究/辩证长文，已修：
  - 入口分类把寒暄标为 chat；answer/chat 使用 native fast_answer 操作，不跑 0/1/both/all 闭合。
  - tools/research 仍由 DGTFNativeRuntime 执行。
- 实测：
  - 你好：engine=sa_core、class=chat、control=fast_answer、audit pass、2.1s，返回“你好！有什么可以帮助你的吗？”
  - 今天日期：class=answer、fast_answer、1.6s，返回正确日期。
  - 读取 README：class=tools、control=layer_scheduler、24.8s、audit pass，答案正确。
- 证据：docs/reports/app_fast_answer_r11.json

## 层 → 工具映射
- tool_ops.LAYER_TOOLS 把 DGTF 四层映射到工具能力：
  - 0 修行：list/find/read/search/system/process
  - 1 研究：read/search/find/web_search/fetch_url/list
  - both 对撞：read/search/web_search/fetch_url/run_python
  - all 元：write/edit/run_shell/run_python/mkdir/copy/move
- NativeToolExecutor 在对应层执行该层工具，证据回写该层上下文。
- 实测读取 README：native_control=layer_scheduler、audit=pass、30.4s，答案核心行正确。
- 证据：docs/reports/app_layer_tools_r12.json

## 层 → 后端映射
- LAYER_BACKENDS 与 LAYER_TOOLS 并列：
  - 0：local / workspace_tools
  - 1：remote / dsh / native_retrieval
  - both：remote / kernel_engine
  - all：native / kernel_engine / remote
- 层执行时同时具备该层工具能力与可用后端集合；架构 meta.layer_map 可审计。
- 证据：docs/reports/app_layer_tools_r12.json

## 状态机能力跳转
- NativeToolExecutor 每层按 layer_capabilities 顺序执行：
  tool:workspace → backend:local/remote/dsh/kernel_engine
- 工具无证据/无答案时，状态机不结束，跳转到该层后端能力；
- 后端仍失败才继续下一能力/layer；jumps 写入 arch.engine.meta.capability_jumps。
- 实测读取 README：
  - layer 1/0/both/all 均 tool 成功，jumps 4 条；
  - audit=pass、30.6s、答案正确；
  - native_control=layer_scheduler。
- 证据：docs/reports/app_capability_jumps_r13.json

## 合一后继承的旧经验
- 答案缓存：fast_answer 走 AnswerCache（workspace fingerprint/任务键），命中直接返回。
- NativeGate：tools/research 的 native run 统一 acquire/release，异常也释放；记录 EWMA。
- 预算地板：native 最少 30000 tokens / 10 calls / 240s，避免半路 budget_insufficient。
- 外部能力：web_search/fetch_url/run_shell/run_python 仍在层工具映射里。
- 审计/发布/验收：外层 11 层继续包裹 native run。
- 入口分类：answer/chat 走 fast_answer；tools/research 才进入四层能力机。
- 失败经验：能力无证据时按 LAYER_CAPS 跳工具→后端；不再退回第二执行内核。
- 证据：docs/reports/app_core_infra_r14.json（日期 1.8s、读 README 33.8s、audit pass、gate=true）

## 全部吸收：DAG / 工具缓存 / 证据缓存
- 多节点 DAG：sa_core 直接执行 exec_plan.orchestration 的节点图；节点用同一个 native 内核，依赖结果注入后继，节点失败回到同一内核单次兜底。
- 工具结果缓存：read/list/find/search/web/fetch 只读工具结果进 AnswerCache（TTL 300s）；写/命令/run_python 不缓存。
- 原生证据检索：research 类先走 native evidence.retrieve（已有 600s 缓存），证据注入 native_evidence。
- 并发闸/预算：tools/research native run 走 NativeGate；DAG 节点预算 60000 tokens/16 calls/600s。
- 实测：
  - 读取 README：layer_scheduler、audit pass、cache 生效；
  - 深度研究 DAG：n1→n2 完成、status done、audit warn、421s（功能通，性能仍慢）。
- 证据：docs/reports/app_dag_retry_r16.json、app_absorbed_r15.json

## 全权限 + DAG 性能优化
- App full 默认权限提升为 danger-full-access（arch.permission 可审计）；工具/写/命令/网络最高权限。
- DAG 深度任务：421s → 159.6s（n1 仅执行 1 层工具，n2 复用结构化结果）。
- 单任务 README：30.4s → 23.8s；日期 fast_answer 2.3s。
- 工具按层选择性执行：非动作任务只在 layer 1 执行工具；动作任务才在 1/all 执行，保留层映射但避免 4 层重复工具循环。
- 证据：docs/reports/app_optimized_r17.json、app_permission_optimized_r18.json

## 全权限 + 极致快路径 + 本地能力安装
- App full 权限 = danger-full-access；arch.permission 可审计。
- 新增 fast_tool：简单只读任务直接工具操作，不再跑四层；README 读取 23.8s → **2.4s**，audit pass。
- 深度 DAG 128.7s（原 159.6s / 421s）。
- 已安装本地能力到 D:\DGTF_runtime_deps：
  bs4/lxml/pypdf/openpyxl/python-docx/python-pptx/Pillow/httpx，
  capabilities/manifest.json all_ok=true。
- 证据：docs/reports/app_fasttool_r20.json、app_fastroute_r19.json

## 边界

- full 模式仍是**显式 opt-in**，不改变普通聊天/普通任务的默认安全边界。
- 真实接管已通过 App HTTP full 闭环；mission 后台路径仍待修；mission worker 在 Windows 下仍可能出现
  mission 文件 replace PermissionError（已有重试，但极端锁文件仍会失败）。
- 外部能力已开 allow_web/allowed_tools，但真正可用的工具集仍取决于运行时
  DSH/远程 API/搜索配置。
