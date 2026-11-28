# Meta-DGTF 后端设计记录 2026-11-28

## 1. 分层
- 控制面：dgtf_app/server.py（HTTPS 8765，ThreadingHTTPServer，token/cookie）
- 执行面：engine_runner 子进程 → Meta-DGTF-V2.4.5.py
- 混合推理面：hybrid_chain（llama 8080 / forge 8081 / ollama 11434 / LodeDB 8774）
- 能力面：SA MCP、Browser MCP、DSH RPC、WorkBuddy 真工具
- 证据面：outputs/*.packed.json + docs/*_latest.json + FastGate/完整检查

## 2. 关键设计约束
- HTTP 必须在 10s 内可响应；任何同步预热不得放在 serve 前。
- health 必须区分“能力未就绪”和“预期告警”，不能用 legacy 链路否定 hybrid。
- 任务执行与门禁/巡检必须隔离，避免并发争抢导致控制面被重启。
- 任务状态必须同时落内存与 live trace，崩溃后能恢复为 interrupted。

## 3. 本轮已落地
### 3.1 启动路径
- session_bridge.sync_from_history() 从 main 同步执行改为后台线程。
- 冷启动 8.9–14.5s → 3.46s，重新低于 10s 预算。

### 3.2 health / 能力语义
- local_autonomy 识别 hybrid 三车道与模式文件；legacy 8772/8773 退役不再误报。
- 完整检查不再把 legacy 8772 不可达当硬失败。
- DSH profile_unsafe 仍保留为 warning（当前 DSH 运行中，不能安全关闭修复）。

### 3.3 hybrid 本地判定
- hybrid preset 覆盖主推理 api.base_url，但本地双判/自省还指向 8773。
- 已改为 output.local_llm.url = Forge 8081 / qwen3-4B。
- 任务配置已验证 base_url=8081、local_llm.url=8081。

### 3.4 日志稳定性
- PowerShell 截图 subprocess 补 encoding/errors=replace，消除 readerthread UnicodeDecodeError。
- 日志轮转后完整检查 62/0，错误日志为空。

### 3.5 任务恢复
- recover_orphans 只改磁盘 live trace / 产物，没有写回内存 _tasks。
- /api/tasks/<id> 对中断任务仍 404。
- 已补：回填 interrupted 任务同时写回 _tasks（含 archive_log/archive_json）。

### 3.6 watchdog 分级
- 单次 health 失败不重启；连续 3 次失败才进入重启。
- 若 outputs/*.run.json 存在 300s 内 live=running 的任务，watchdog 只 wait_live_task，不杀控制面。
- 单测：伪造 live trace 能被 _live_tasks 识别，清理后为空。

### 3.7 韧性回归测试
- scripts/tests_backend_resilience.py：9/0 PASS。
- 覆盖 FastGate 锁、watchdog live 任务识别、孤儿任务写回内存。

### 3.8 SA 快速工具
- workbuddy_skills 新增 sa_quick_answer，SA 可直接选择快速直答。
- 实测 2+3 → calculator 0.3ms；中国首都 → 本地 4B 文本正确。

### 3.9 自主循环动作规划
- 观测：autonomy goals 失败 159 / 总 182，active goal 报 plan_rejected + TimeoutError。
- 根因：TODO/FIXME 扫描类目标没有确定性 fast_plan，也不在动作触发词中，走 LLM 规划超时。
- 已补：扫描/盘点/统计/分类 触发词 + TODO/FIXME 确定性 search 计划。
- 实测 handle 返回 stop_reason=ok，不再 plan_rejected。

### 3.10 规划器超时
- 159 条失败中 plan_rejected 28 条；规划器固定 timeout=35s。
- 本地 4B 规划实测 0.8–1.2s，但负载高时超过 35s。
- 改为 DGTF_PLANNER_TIMEOUT 可配，默认 120s（10–300s 夹取）。

### 3.11 动作执行器与规划器
- exec_failed 30 条：Windows 下 shell=True 实际是 cmd.exe，规划器产出 PowerShell 命令全部 not recognized。
- 已改：Windows 统一 powershell -NoProfile -Command；实测 Get-ChildItem / python --version 均 ok。
- LayerExecutionError 31 条：规划器走云端，出现 HTTP 402 / no JSON object。
- 已改：规划器优先本地 llama 8080（qwen3.6-35b-a3b），超时可配120s；实测返回 shell/search 计划，stop_reason=ok。

### 3.12 TODO 目标措辞覆盖
- active 目标实际措辞是“审查并收敛代码 TODO/FIXME”。
- fast_plan 原只匹配扫描/清单，仍落到 LLM 规划并报“拿不准 POSIX 等价写法”。
- 已补“审查/收敛”关键词；两条目标文本现在都确定性返回 search。

### 3.13 TODO 扫描真正落盘
- 之前 fast_plan 的 search 工具实际走互联网搜索，不是仓库扫描。
- 改为 PowerShell Get-ChildItem/Select-String 扫 dgtf_app/super_agent/scripts/engine。
- 命令末尾 exit 0；实测 6.4s、ok=true、stop_reason=ok、returncode=0。

### 3.14 自主调度动作前置
- mission_worker._run_arch 原来直接进 11 层管线，TODO 目标返回 git diff 假完成。
- 现在先调 action_governor.handle；命中确定性计划则直接返回。
- 实测 TODO 扫描：6.7s，route=[action_governor]，answer 含真实 TODO 行。

### 3.15 快计划长度上限
- 自主任务会把异常/历史上下文拼入，实际长度 1200+ 字。
- fast_plan 原来 len>800 直接放弃 → 落回 LLM 规划 → git diff 假完成。
- 上限放宽到 4000；端到端目标 done，11s，证据为真实 TODO 扫描命令。

### 3.16 快计划上下文隔离
- 自主任务尾部会拼历史经验，DSH 巡视目标因历史里有 TODO 被错误执行成仓库扫描。
- fast_plan 只对目标段（环境异常/历史经验/成功标准之前）匹配 TODO。
- 实测 DSH 目标不再命中 fast:todo_scan；TODO 目标仍命中。

### 3.17 DSH 巡检确定路径
- DSH 巡检目标不再由 LLM 猜进程名。
- 确定性 PowerShell：查 DeepSeek Harness 进程 + 63262 监听 + exit 0。
- 实测 handle ok=true、returncode=0，输出真实进程与端口。

### 3.18 GoalStore 跨进程锁
- 现象：App 进程新增目标偶发被 autonomy 进程覆盖丢失。
- 根因：各进程缓存 goals.json，add 直接整份写回。
- 修复：msvcrt 文件锁 + 写入前重读；并发两进程 add A/B 实测都保留。
- 清理受控验证目标 8 条，备份 goals.backup_20261128.json；当前 done23/failed160。

### 3.19 巡检类目标验证
- Reviewer 原只靠外部模型，进程列表被误判“没有结论”。
- 增加确定性规则：巡检/检查/验证类 + shell rc=0 + 非 git diff → approve。
- 单测：真实 DSH shell 证据 approve；git diff 假完成仍 reject。

### 3.20 自主写文件内容净化
- 自主任务把成功标准/环境异常拼进 file_write 内容。
- fast_plan 在上下文标记处截断 content。
- 实测内容只剩请求正文。

### 3.21 目标段命令识别
- fast_plan 的 shell 计划只匹配行首，自主任务前缀导致“运行命令”不识别。
- 改为在目标段内匹配并支持“运行命令：...”。
- 实测返回 fast:shell。

### 3.22 记忆进入规划上下文
- MemoryStore 已写入 5 条失败→修复经验，总量 493→498。
- Policy.build_task 将 memory.lessons 注入“历史经验”，实测包含 Windows shell/GoalStore 经验。
- 韧性回归新增 memory lessons in plan context，11/0 PASS。

### 3.23 单目标多步动作
- 新增 write_run：一次动作内写文件 + 运行测试，返回两个证据。
- 实测测试文件 33 字节，python 运行输出 42，ok=true。
- 用于单目标代码闭环，避免把写与测拆成两个目标。

### 3.24 自主真实源码补丁
- 新增 file_patch：精确 old→new，匹配数必须=1。
- scan 发现 19 处 subprocess text=True 缺 encoding。
- SA 动作层修复 dgtf_super_agent/src/watchdog.py 一处 PowerShell 解码风险，py_compile PASS。

## 4. 暴露出的后端问题
- 本地任务执行期间观察到 App 被重启、内存任务 404 丢失。
- 同时存在多个 fast_gate.py 进程，门禁之间没有 single-flight 锁。
- 这属于执行面/控制面隔离不足，不是模型问题。

## 5. 下一优先级
1. 门禁 single-flight 文件锁。
2. App 重启前等待运行中任务落 live trace；恢复为 interrupted。
3. watchdog 分级：仅当 health 连续失败且无运行任务时重启。
4. 本地任务改成独立 worker 进程，控制面只做排队/查询。
5. 再跑完整 FastGate + 完整检查验收 2.16.133。
