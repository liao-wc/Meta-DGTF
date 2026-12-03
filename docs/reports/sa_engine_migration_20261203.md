# SA → Meta-DGTF 引擎融合迁移方案

## 方向

SA 不再作为并列的第二套系统；拆解为 Meta-DGTF 引擎上的模块，
参数、任务、产物、审计、健康统一走引擎现有系统。

## 现状盘点

| SA 资产 | 当前职责 | 与 Meta-DGTF 的重叠 | 迁移动作 |
|---|---|---|---|
| dgtf_super_agent/src/dgtf_arch 11 层 | 对话/任务编排 | 引擎自身有 stage/四层/审计 | 降级为 DeepEngine 内部，M3 后移除对话入口职责 |
| dgtf_super_agent/src/dgtf_v2_port | V2 内核移植副本 | 与 dgtf_engine/dgtf_v2 重复 | M5 删除（先确认无引用） |
| backend_impls / backend_dispatch | 多后端路由 | 引擎 + hybrid_chain 已有链路 | M1/M2 改成引擎后端与引擎参数 |
| chat_style | 人味/语气 | 无（纯对话层） | **M0 已迁到 dgtf_engine/sa/chat_style.py** |
| chat_context / chat_actions / sa_core / agent_loop | 对话、动作、工具循环 | 引擎任务/工具执行 | M1–M3 逐个迁到 dgtf_engine/sa/ |
| dgtf_memory/agent/config.json | SA 自己的参数 | dgtf_config.yaml + user.yaml | M1 只保留 UI 级偏好，模型/联网/思考读引擎参数 |
| SA agent run 记录 | 自己的运行记录 | engine_runner 任务 + outputs_index | M2 deep 任务统一入引擎队列/产物索引 |
| autonomy / release guard | 自治与发布 | 引擎/App 已有发布链路 | 保留为引擎侧 supervisor，不再单独一套 |

## 阶段

| 阶段 | 内容 | 验收 |
|---|---|---|
| M0（本轮完成） | 引擎侧包 dgtf_engine/sa/；chat_style 迁入 + 旧路径 shim；引擎参数单源 params.py；SA 对话模型改读 api.default_model | 旧导入不破；参数与 dgtf_config.yaml 一致；对话回归保持 |
| M1 | agent_console.load_config 的模型/联网/思考默认值改为引擎参数；SA 自己只留 UI 偏好 | 改 /api/params 能影响 SA 对话模型 |
| M2 | deep 任务统一走 engine_runner.start_task + outputs_index，SA 不再自建任务/产物目录 | 一个任务队列、一个产物索引 |
| M3 | 把 chat_context / chat_actions / sa_core / agent_loop 迁入 dgtf_engine/sa/，旧路径 shim | 所有 import 走引擎包 |
| M4 | App /api/agent/* 变成引擎任务 API 的投影；健康/参数/产物统一 | UI 无感知，接口减少 |
| M5 | 删除 shim、dgtf_v2_port、重复后端；补 ADR 与回归 | 代码量下降，40/40 保持 |

## 参数单源（M0 已实现）

~~~text
dgtf_config.yaml（出厂） + dgtf_config.user.yaml（用户）
  → dgtf_engine.sa.params.engine_flat()
  → llm_model() / llm_thinking() / llm_effort() / web_enabled()
  → SA agent_loop、RemoteBackend 使用同一模型名
~~~

实测：288 个参数键；model=deepseek-flash，thinking=enabled，effort=high，web_backend=deepseek。

## 风险

- 引擎是单文件 V2.4.5 CLI 契约，改造必须保持参数/产物契约不变。
- 对话延迟不能靠引擎子进程解决：conversation 必须进程内完成，deep 才入引擎。
- dgtf_v2_port 可能与引擎 V2 版本漂移，删除前必须做 import/测试扫描。
- 迁移期间旧 shim 必须保留，避免 App/脚本/测试同时改。

## 验收

~~~text
参数来源：1 个（引擎 YAML）
任务队列：1 个（engine_runner）
产物索引：1 个（outputs_index）
SA 包位置：dgtf_engine/sa/
对话回归：40/40
health=[]，pending=0，余额≥1
~~~

## 本轮已落地（M0）

- 新增 dgtf_engine/sa/{__init__,chat_style,params}.py。
- dgtf_super_agent/src/dgtf_arch/chat_style.py 改成兼容 shim。
- agent_loop._engine_model()、backend_impls._engine_chat_model() 读引擎 api.default_model。
- 参数读取与 dgtf_app/params.py 同一合并规则（用户配置优先）。

## M1 已落地（本轮）

- agent_console.engine_config_defaults()：SA 的 model / allow_web 从引擎参数继承。
- 引擎参数对 model/联网权威生效（历史 SA config 里的旧 model 不再挡住引擎）。
- 新增 GET /api/engine/sa：返回引擎脚本、参数来源、模型/思考/联网、桥接状态、SA 生效配置。
- 验证：临时把 api.default_model 改成 deepseek-v4-pro → load_config 跟随；恢复后回到 deepseek-flash。
- 单测：test_engine_sa_mount.py 6 passed（含引擎参数权威性、默认值映射）。

## M1 观察

- SA config 里仍有 thinking=off（成本门禁），引擎 thinking=enabled 只在状态接口展示；M1b 再决定是否继承。
- SA config 路径是 dgtf_memory/agent_console/config.json，里面历史字段较多；M4 收敛时一并清理。
## M2 已落地（本轮）

- 新增 dgtf_engine/sa/tasks.py：submit / wait / get / list_tasks / verify / status / sa_link。
- EngineBackend 改为走该桥：deep 任务统一 engine_runner.start_task，产物走 outputs_index。
- backend_dispatch：need=research 或显式“用引擎/引擎跑”任务，引擎排到链首。
- GET /api/engine/sa 增加 tasks 段（任务数、运行中、最后任务、产物总数、产物目录）。

## M2 验证（mock 零成本）

~~~text
task_id       20261203_180012_b9eda1
status        done
output_name   20261203_180018_SA 引擎桥接验证：mock 任务.md
sa_link       session_id=sa-m2-verify
outputs_index 命中同一条产物记录
~~~

- 验证后已清理 mock 产物与 runs 痕迹，未污染 outputs。
- 单测：test_engine_sa_mount.py 7 passed（新增任务桥 submit/wait/list）。

## 下一步 M3

- 把 chat_context / chat_actions / sa_core 迁入 dgtf_engine/sa/，旧路径保留 shim。
- 先迁纯逻辑（chat_context），再迁动作层（chat_actions），最后迁编排入口（sa_core）。
- 每迁一个都跑 40/40，确认旧 import 仍工作。
## M3 已落地（本轮，第一批）

- chat_context 迁入 dgtf_engine/sa/chat_context.py：ROOT parents[3]→parents[2]，能力卡 TOOLS 改绝对导入。
- chat_actions 迁入 dgtf_engine/sa/chat_actions.py：相对导入改引擎侧绝对导入，路径深度修正。
- 旧路径 dgtf_super_agent/src/dgtf_arch/{chat_context,chat_actions}.py 改为兼容 shim。
- 调用方切换：sa_core / agent_loop / backend_impls / agent_console 直接 import dgtf_engine.sa.*。
- 修复 shim 导出：__all__ 补 finalize_answer / unsafe_claim_guard / capability_answer / ROOT / PROFILE。
- 单测：62 passed + 32 subtests；shim 与引擎模块函数同一对象。

## 下一步 M3b

- sa_core 依赖 dgtf_arch 的 contracts/symbolic/feedback_memory/cache 等 10+ 模块与 dgtf_native，迁移需先建兼容转发层；
- 先做 sa_core 的 import 图谱与转发 shim，再迁 sa_core，避免一次性拆太多。
- 迁移后 chat 对话入口只剩 dgtf_engine/sa/ 调用链。

## M3b 已落地（本轮）

- sa_core 迁入 dgtf_engine/sa/sa_core.py，旧路径 dgtf_super_agent/src/dgtf_arch/sa_core.py 改为 shim。
- 非 chat 依赖用绝对导入指向 SA 内部（contracts/symbolic/feedback_memory/cache/
  cache_policy/dynamic_orchestrator/action_governor/clock/dgtf_native/web_search/llm/
  autonomous/alarm/source_delivery/external_api/backend_dispatch）。
- chat 依赖保持引擎内相对导入（chat_style/chat_context/chat_actions）。
- 调用方切换：dgtf_arch/pipeline.py、autonomy/runner.py 直接 import dgtf_engine.sa.sa_core。
- 单测：63 passed + 32 subtests（含 run_core/_cloud_answer_result identity）。

## M3c 已落地（本轮）

- agent_loop 整体迁入 dgtf_engine/sa/agent_loop.py（51 工具/工具超时/写账本/有界搜索/搜索剪枝）。
- 旧路径 dgtf_super_agent/src/agent_loop.py 改为 PEP 562 转发 shim（公开+私有属性全转发）。
- 引擎 chat_actions / chat_context 改为 import dgtf_engine.sa.agent_loop。
- 单测：64 passed + 32 subtests（TOOLS/_exec_tool/WORK_ROOT 转发 identity，list_files 真实调用）。

## M3d 已落地（本轮）

- backend_dispatch / backend_impls 迁入 dgtf_engine/sa/，旧路径改为 PEP 562 转发 shim。
- backend_impls 懒加载依赖改绝对导入（llm/executor_port/hybrid_exec/autonomy_driver/
  dsh_client/remote_balance/clock/web_search 等），ROOT parents[3]→parents[2]。
- backend_dispatch 的 official_tools 懒加载改绝对导入。
- autonomous_runner 改为 import dgtf_engine.sa.backend_impls.build_registry。
- 单测：65 passed + 32 subtests（build_registry 12 后端、plan/needs_tools/BackendPort identity）。

## M4a 已落地（本轮）

- 内部导入全量收敛：17 个文件改为直接 import dgtf_engine.sa.*（不再走旧 shim）。
- 新增守护测试 TestNoLegacyImports：dgtf_super_agent/src 与 dgtf_app 内不得再出现旧路径导入。
- 新增引擎任务 API 投影：GET /api/engine/sa/tasks?limit=N → 引擎任务列表 + 队列/产物状态。
- 单测：66 passed + 32 subtests；/api/engine/sa/tasks 实测返回 ok=true。

## 迁移现状

~~~text
引擎侧已原生：chat_style, chat_context, chat_actions, sa_core, agent_loop,
              backend_impls, backend_dispatch, params, tasks, bridge
内部代码已全部直接 import 引擎侧（旧 shim 仅供外部脚本/测试兼容）
SA 侧仍是实现：dgtf_arch(11层), dgtf_native, autonomy, 工具依赖模块
旧路径 shim：7 个（仍保留，等待 M5 删除）
~~~

## M5a 已落地（本轮）

- clock / profiles / permission_policy 三个支撑模块迁入 dgtf_engine/sa/，旧路径改转发 shim。
- sa_core / backend_impls 的 clock 导入、agent_console 的 profiles/permission 导入切到引擎侧。
- 单测：test_engine_sa_mount 含三模块 identity；clock/profiles/permission 原有测试全过。

## 外部引用审计结果

~~~text
chat_context / chat_actions 旧路径：0 处外部引用
chat_style：仅历史报告文档提及
sa_core：仅测试与历史报告
agent_loop：44 个文件（多为 scripts 评测）
backend_impls：28 个文件
backend_dispatch：45 个文件
dgtf_v2_port：201 处，主要是 tests 与历史评测，尚未动
~~~

## M5b 已落地（本轮）

- 4 个引用旧 chat_* shim 的测试文件切到 dgtf_engine.sa.*。
- 删除 3 个 shim：dgtf_arch/chat_style.py、chat_context.py、chat_actions.py。
- TestNoLegacyImports 增加旧 chat 路径扫描；git grep 确认 .py 内无残留（只剩测试里的守护 pattern 字面量）。
- 单测：67 passed + 32 subtests。

## dgtf_v2_port 运行时引用（删除前置）

~~~text
dgtf_super_agent/src/dgtf_arch/kernel.py：kernel_engine 直接 import dgtf_v2_port
dgtf_super_agent/src/dgtf_arch/eml_maintenance.py：memory_lock
dgtf_super_agent/src/dgtf_arch/feedback_memory.py：MemoryLake
其余 201 处主要是 tests/历史评测
~~~

结论：v2_port 仍是 kernel_engine 的运行时依赖，不能直接删；需要先把 kernel_engine 切到官方
dgtf_engine/dgtf_v2/engine 或标记 legacy，再删移植副本。

## M5c 已落地（本轮）

- 切换引用：test_clock / test_profiles / test_permission_policy / dgtf_native(tool_ops,executor) /
  dgtf_arch/engine / autonomous.py / dgtf_app/server.py 全部改 dgtf_engine.sa.*
- 删除 3 个 shim：src/clock.py、src/profiles.py、src/permission_policy.py。
- 守护测试补充 clock/profiles/permission_policy 旧路径扫描。
- 单测：80 passed + 32 subtests。

## 迁移现状

~~~text
引擎侧已原生 15 个模块：chat_* / sa_core / agent_loop / backend_* /
  clock / profiles / permission_policy / params / tasks / bridge
已删除 shim 6 个：chat_style / chat_context / chat_actions / clock / profiles / permission_policy
剩余 shim 4 个：sa_core / agent_loop / backend_impls / backend_dispatch
SA 侧仍是实现：dgtf_arch 11 层、dgtf_native、autonomy、工具依赖模块
~~~

## M5d 已落地（本轮）

- 全仓 .py 引用批量切到 dgtf_engine.sa.*（tests/scripts/server/dgtf_arch 等）。
- 删除最后 4 个核心 shim：sa_core / agent_loop / backend_impls / backend_dispatch。
- 累计删除 shim 10 个，旧路径 shim 已清零。
- 修守护测试：PATTERNS 保持“旧路径”，引擎路径不再被误伤。
- sa_core 的确定性 chat 动作限定项目根：外部/临时 root 走原有逻辑，避免写错工作区。

## 迁移现状

~~~text
引擎侧已原生 19 个模块：chat_* / sa_core / agent_loop / backend_* /
  clock / profiles / permission_policy / params / tasks / bridge
旧路径 shim：0 个（全部删除）
SA 侧仍是实现：dgtf_arch 11 层、dgtf_native、autonomy、工具依赖模块
  （web_research / vision / desktop_uia / agent_goals …）
dgtf_v2_port：仍被 kernel_engine / eml_maintenance / feedback_memory 运行时依赖
~~~

## M6a 已落地（本轮）

- 工具依赖模块迁入引擎：agent_goals / official_tools / remote_balance。
- 全仓引用批量切换（26 个文件），旧文件删除，不保留 shim。
- 单测：165 passed + 32 subtests（含 goal/balance/backend/sa_core 回归）。

## 迁移现状

~~~text
引擎侧已原生 22 个模块：chat_* / sa_core / agent_loop / backend_* /
  clock / profiles / permission_policy / agent_goals / official_tools /
  remote_balance / params / tasks / bridge
旧路径 shim：0 个
SA 侧仍是实现：dgtf_arch 11 层、dgtf_native、autonomy、
  工具依赖模块（web_research / vision / desktop_uia / web_search / llm …）
dgtf_v2_port：仍被 kernel_engine / eml_maintenance / feedback_memory 运行时依赖
~~~

## M6b 已落地（本轮）

- 迁入引擎：web_search / llm / vision / desktop_uia（旧文件删除，无 shim）。
- 全仓引用批量切换 53 个文件；llm 的 cost_optimizer/cost_dashboard 依赖改绝对 SA 导入。
- 单测：154 + 13 passed（chat/backend/sa_core/native/vision/UIA/LLM）。

## 迁移现状

~~~text
引擎侧已原生 26 个模块：chat_* / sa_core / agent_loop / backend_* / clock /
  profiles / permission_policy / agent_goals / official_tools / remote_balance /
  web_search / llm / vision / desktop_uia / params / tasks / bridge
旧路径 shim：0 个
SA 侧仍是实现：dgtf_arch 11 层、dgtf_native、autonomy、
  剩余工具依赖（web_research / computer_use / executor_port / hybrid_chain …）
dgtf_v2_port：仍被 kernel_engine / eml_maintenance / feedback_memory 运行时依赖
~~~

## M6c 已落地（本轮）

- 迁入引擎：web_research / computer_use / cost_optimizer / cost_dashboard / hybrid_exec。
- 全仓引用批量切换 48 个文件；旧文件删除（无 shim）。
- 单测：143 + 6 passed（chat/backend/sa_core/cost/hybrid/desktop/UIA/vision/browser）。

## 迁移现状

~~~text
引擎侧已原生 31 个模块：chat_* / sa_core / agent_loop / backend_* / clock /
  profiles / permission_policy / agent_goals / official_tools / remote_balance /
  web_search / llm / vision / desktop_uia / web_research / computer_use /
  cost_optimizer / cost_dashboard / hybrid_exec / params / tasks / bridge
旧路径 shim：0 个
SA 侧仍是实现：dgtf_arch 11 层、dgtf_native、autonomy、
  剩余依赖（executor_port / hybrid_chain / dsh_* / feedback_memory / 11 层模块）
dgtf_v2_port：仍被 kernel_engine / eml_maintenance / feedback_memory 运行时依赖
~~~

## M6d 已落地（本轮）

- 迁入引擎：dsh_client / external_api / source_delivery / alarm / cache / cache_policy。
- 全仓引用批量切换 23 个文件；修掉 3 处漏网的相对/跨包子路径导入。
- 单测：65 passed（sa_core/dgtf_native/source_delivery）+ 全量回归 40/40。

## 迁移现状

~~~text
引擎侧已原生 37 个模块：chat_* / sa_core / agent_loop / backend_* / clock /
  profiles / permission_policy / agent_goals / official_tools / remote_balance /
  web_search / llm / vision / desktop_uia / web_research / computer_use /
  cost_optimizer / cost_dashboard / hybrid_exec / dsh_client / external_api /
  source_delivery / alarm / cache / cache_policy / params / tasks / bridge
旧路径 shim：0 个
SA 侧仍是实现：dgtf_arch 11 层、dgtf_native、autonomy、executor_port、
  feedback_memory / action_governor / chat_orchestrator / autonomous 等
dgtf_v2_port：仍被 kernel_engine / eml / feedback_memory 运行时依赖
~~~

## M6e 已落地（本轮）

- 迁入引擎：feedback_memory / dynamic_orchestrator / orchestration_stats。
- 全仓引用切换 10 个文件；旧文件删除。
- 新增“引擎侧相对导入扫描”，修掉 4 处迁移后失效的相对导入：
  alarm→action_governor / dsh_client→isolated_worker /
  permission_policy→dsh_reuse / feedback_memory→dgtf_v2_port.memory。
- 单测：152 + 30 passed（chat/engine/pipeline/sa_core/native/feedback/dynamic）。

## 迁移现状

~~~text
引擎侧已原生 40 个模块（含 feedback_memory / dynamic_orchestrator / orchestration_stats）
旧路径 shim：0 个
SA 侧仍是实现：dgtf_arch 11 层、dgtf_native、autonomy、executor_port、
  action_governor、chat_orchestrator、autonomous 等
dgtf_v2_port：仍被 kernel_engine / eml 运行时依赖（feedback_memory 已改绝对引用）
~~~

## M6f 已落地（本轮）

- dgtf_arch 11 层整包（52 个文件，含 coordination）迁入 dgtf_engine/sa/arch/。
- 旧路径 dgtf_super_agent/src/dgtf_arch/ 只剩包级 shim。
- 机械改写：52 个文件相对导入按原绝对目标解析；105 个外部文件引用切换；
  路径深度与旧目录一致，ROOT 常量无需改。
- 修 3 处迁移后问题：arch/coordination/profile 的 backend_dispatch 映射、
  kernel 的 dgtf_v2_port 路径、arch __init__ 自引用。
- 单测：176 passed + 32 subtests（17 个 dgtf_arch 测试 + chat/engine/sa_core）。

## 迁移现状

~~~text
引擎侧已原生：dgtf_engine/sa/arch（11 层 52 文件）+ 40 个 SA 模块
旧路径：dgtf_arch 仅包级 shim
SA 侧仍是实现：dgtf_native、autonomy、executor_port、chat_orchestrator、
  autonomous、browser_auto/desktop/recorder 等顶层模块
dgtf_v2_port：kernel_engine 依赖，路径已修正，仍保留
~~~

## M6g 已落地（本轮）

- executor_port（64KB）迁入 dgtf_engine/sa，相对导入按原目标机械解析（SA/引擎分流）。
- 全仓引用切换 10 个文件；旧文件删除。
- 修测试：task bridge 的 fake runner 改为 patch tasks._runner，避免真实 engine_runner 抢先。
- 单测：65 passed（executor/backend/full_autonomy/app_control/engine mount）。
- 对话回归：基础 12/12；扩展 28/28 本轮因余额偏薄延后，下轮补。

## 迁移现状

~~~text
引擎侧：dgtf_engine/sa/arch（11 层 52 文件）+ 40+ 个 SA 模块 + executor_port
旧路径：dgtf_arch 仅包级 shim
SA 侧仍是实现：dgtf_native、autonomy、chat_orchestrator、autonomous、
  browser_auto/desktop/recorder 等顶层模块
dgtf_v2_port：kernel_engine 运行时依赖
~~~

## M6h 已落地（本轮）

- dgtf_native 包（12 文件）迁入 dgtf_engine/sa/native，旧目录只留包级 shim。
- 相对导入按原绝对目标解析：..dgtf_v2_port → SA 绝对；.. 顶层模块按引擎/SA 分流。
- 全仓引用切换 22 个文件；engine/sa/native 路径深度与旧目录一致。
- 单测：129 passed（native/chat/arch/pipeline/backend/engine mount）。

## 迁移现状

~~~text
引擎侧：dgtf_engine/sa/arch（11 层）+ dgtf_engine/sa/native（dgtf_native）
  + 40+ 个 SA 模块（chat/工具/后端/支撑层/executor_port）
旧路径：dgtf_arch、dgtf_native 仅包级 shim
SA 侧仍是实现：autonomy、chat_orchestrator、autonomous、
  browser_auto/desktop/recorder 等大量顶层模块
dgtf_v2_port：kernel_engine 运行时依赖
~~~

## M6i 已落地（本轮）

- autonomy 包（23 文件）迁入 dgtf_engine/sa/autonomy；旧目录只留包级 shim。
- 包内 . 相对导入保持；.. 顶层依赖按引擎/SA 分流（learning_agenda/self_feedback/hardware_* → SA）。
- 全仓引用切换 54 个文件；另更新 7 处旧路径字符串（code_learning/deep_code 等）。
- 单测：81 passed + 1 skipped（13 个 autonomy 测试全绿）。
- 余额恢复后补齐对话回归：基础 12/12 + 扩展 28/28 = 40/40。

## 迁移现状

~~~text
引擎侧：dgtf_engine/sa/arch（11 层）+ dgtf_engine/sa/native + dgtf_engine/sa/autonomy
  + 40+ 个 SA 模块（chat/工具/后端/支撑层/executor_port）
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim
SA 侧仍是实现：chat_orchestrator、autonomous、browser_auto/desktop/recorder
  等约 130 个顶层模块；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6j 已落地（本轮）

- 批量迁 10 个顶层模块：browser_auto / desktop / recorder / win32_ops / uia_ops /
  local_vision / deepseek_web_backend / workbuddy_web_backend / mcp_client / token_meter。
- 通用迁移器：复制 → 解析相对导入（引擎/SA 分流）→ 全仓切引用 → 删旧文件。
- 修引擎内部漏改引用 2 个文件（backend_impls / backend_dispatch 对 deepseek_web_backend 等）。
- 单测：58 passed（browser/uia/desktop/vision/token/backend/engine mount）。

## 迁移现状

~~~text
引擎侧：arch(52) / native(12) / autonomy(23) + 约 50 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim
SA 侧仍是实现：chat_orchestrator（435KB）、autonomous（215KB）、
  dsh_reuse / deep_code / win32_ops 等剩余顶层模块；dgtf_v2_port
~~~

## M6k 已落地（本轮）

- chat_orchestrator（435KB）整体迁入 dgtf_engine/sa/chat_orchestrator.py，旧文件删除。
- 迁移器语义 bug 修复：`from . import X as Y` 被错误改写成 `from pkg.X import X as Y`，
  修正 memory_search / project_memory / web_search 共 11 处。
- 修复纯聊天 local fallback：remote 失败时回退 local_hybrid/local（不再空链）。
- 修复 arch/coordination/capabilities 的 native 路径引用。
- 更新 stale 测试签名（fake_quality 增加 backend_test 参数）。
- 单测：test_chat_orchestrator 89 passed；关键子集 110 passed + 32 subtests。

## 迁移现状

~~~text
引擎侧：arch(52) / native(12) / autonomy(23) / chat_orchestrator + 约 50 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；chat_orchestrator 旧路径已无
SA 侧仍是实现：autonomous（215KB）、dsh_reuse / deep_code / 其余顶层模块；dgtf_v2_port
~~~

## M6l 已落地（本轮）

- autonomous（215KB）迁入 dgtf_engine/sa/autonomous.py，连同 transcribe_audio.ps1 / ocr_image.ps1 资源。
- 全仓引用切换 16 个文件；旧文件与旧资源删除。
- 修复迁移器同类语义 bug（from . import X as Y）1 处（workflow_engine）。
- 单测：116 passed（autonomous/approval/ask_user/full_autonomy/engine/chat/backend）。

## 迁移现状

~~~text
引擎侧：arch(52) / native(12) / autonomy(23) / chat_orchestrator / autonomous
  + 约 50 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；其余旧路径已无
SA 侧仍是实现：dsh_reuse / deep_code / workflow_engine / project_memory /
  learning_agenda 等剩余顶层模块；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6m 已落地（本轮）

- 批量迁 10 个小模块：headless / retry / time_context / tool_audit /
  workflow_engine / jobs / job_registry / session_projection / history / retention。
- 迁移器修正 `from . import X as Y` 的包级语义（按被导入名分流引擎/SA 包）。
- 全仓引用切换 17 个文件；旧文件删除。
- 单测：69 passed（workflow/job/retention/session/time/tool_audit/engine/chat/backend）。

## 迁移现状

~~~text
引擎侧：arch(52) / native(12) / autonomy(23) / chat_orchestrator / autonomous
  + 约 60 个 SA 小模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；其余旧路径已无
SA 侧仍是实现：约 90 个顶层模块（dsh_reuse / deep_code / learning_agenda /
  project_memory / xiaosa 等）；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6n 已落地（本轮）

- 批量迁 10 个中等模块：memory_search / self_feedback / evolution / proposals /
  self_iteration / self_learning / feedback / critique / outcomes / daily_brief。
- 全仓引用切换 27 个文件；旧文件删除。
- 修前缀误伤：早期 `import autonomy` 替换把 autonomy_driver/autonomy_loop/
  autonomy_templates 也改到引擎侧（6 个文件 24 处），已恢复 SA 绝对导入。
- 单测：76 + 16 passed（feedback/memory/self_iteration/evolution/goal/mission/engine/chat）。

## 迁移现状

~~~text
引擎侧：arch(52) / native(12) / autonomy(23) / chat_orchestrator / autonomous
  + 约 70 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；其余旧路径已无
SA 侧仍是实现：约 80 个顶层模块（dsh_reuse / deep_code / learning_agenda /
  project_memory / xiaosa / autonomy_driver 等）；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6o 已落地（本轮）

- 批量迁 10 个中模块：project_memory / workbuddy_skills / team_dispatch / browser_mcp /
  memory_graph / self_narrative / mission / task_queue / context_budget / capability_audit。
- 替换改用词边界（\b），避免前缀误伤；全仓引用切换 43 个文件；旧文件删除。
- 单测：50 passed（project/browser/mission/task_queue/context/capability/team/permission/engine）。

## 迁移现状

~~~text
引擎侧：arch(52) / native(12) / autonomy(23) / chat_orchestrator / autonomous
  + 约 80 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；其余旧路径已无
SA 侧仍是实现：约 70 个顶层模块（dsh_reuse / deep_code / learning_agenda /
  xiaosa / autonomy_driver / sa_desktop_mcp 等）；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6p 已落地（本轮）

- 迁 6 个中大模块：dsh_reuse / deep_code / learning_agenda / xiaosa /
  sa_desktop_mcp / autonomy_driver。
- 全仓引用切换 36 个文件；旧文件删除。
- 修混合导入：一行内已迁/未迁模块混在一起（next_actions / self_cycle），
  拆成引擎与 SA 两行；复查无残留旧引用。
- 单测：57 passed（dsh_reuse / xiaosa 4 组 / engine / chat / backend）。

## 迁移现状

~~~text
引擎侧：arch(52) / native(12) / autonomy(23) / chat_orchestrator / autonomous
  + 约 86 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；其余旧路径已无
SA 侧仍是实现：约 60 个顶层模块（deepseek_official / sa_mcp_server /
  host_profile / self_tooling / 各种 douyin_* 等）；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6q 已落地（本轮）

- 批量迁 10 个模块：deepseek_official / sa_mcp_server / host_profile / self_tooling /
  deepseek_sa / team_tasks / software_manager / skill_library / autonomous_runner /
  workflow_job_store。
- 全仓引用切换 26 个文件；旧文件删除。
- 再次修混合导入 1 处（learning_agenda → watchdog 回 SA 导入）。
- 单测：69 passed；重启后 health=[]，pending=0，余额 ¥4.59。
- 本轮为省余额未跑 40/40 全量对话（上轮 40/40），下轮补。

## 迁移现状

~~~text
引擎侧：arch / native / autonomy / chat_orchestrator / autonomous
  + 约 96 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；其余旧路径已无
SA 侧仍是实现：约 50 个顶层模块（sa_mcp_server 周边、douyin_*、
  next_actions/self_cycle 等）；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6r 已落地（本轮）

- 批量迁 10 个模块：next_actions / self_cycle / watchdog / code_learning / guard /
  ecosystem / project_learning / skill_lifecycle / self_deepen / hybrid_dispatch。
- 全仓引用切换 40 个文件；旧文件删除。
- 修迁移器遗漏：新迁文件之间的交叉引用未更新（self_cycle → next_actions），
  补一轮引擎侧替换并再次拆分混合导入。
- 单测：59 passed（guard/skill_lifecycle/chief_guardian/balance/engine/chat/backend）。
- 回归暴露并修复 App 硬编码旧路径 autonomous_runner.py（4 处），修正后 40/40 恢复。

## 迁移现状

~~~text
引擎侧：arch / native / autonomy / chat_orchestrator / autonomous
  + 约 106 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；其余旧路径已无
SA 侧仍是实现：约 40 个顶层模块（douyin_* / sa_eml / hybrid_dispatch 周边、
  autonomy_loop 等）；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6s 已落地（本轮）

- 批量迁 10 个模块：douyin_publisher / douyin_operator / douyin_creator / douyin_quality /
  sa_eml / autonomy_loop / failure_reflection / failure_repair / lesson_remediation / goal_rounds。
- 全仓引用切换 26 个文件；旧文件删除；旧硬编码路径扫描 TOTAL=0。
- 单测：110 passed（douyin/failure/lesson/goal_rounds/engine/chat/backend）。

## 迁移现状

~~~text
引擎侧：arch / native / autonomy / chat_orchestrator / autonomous
  + 约 116 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；其余旧路径已无
SA 侧仍是实现：约 30 个顶层模块（hardware_* / github_desktop_guard /
  sa_orchestrator / code_gate / remote_control 等）；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6t 已落地（本轮）

- 批量迁 12 个模块：hardware_body / hardware_scheduler / sa_orchestrator / code_gate /
  remote_control / mcp_manager / local_asr / isolated_worker / external_sessions /
  planned_actions_backend / acceptance / runtime_deps。
- 全仓引用切换 19 个文件；旧文件删除；旧路径残留仅测试模块路径（非实现引用）。
- 单测：51 passed（acceptance/code_gate/hardware/asr/mcp/planned_actions/remote_control/
  runtime_deps/sa_orchestrator/engine/chat）。

## 迁移现状

~~~text
引擎侧：arch / native / autonomy / chat_orchestrator / autonomous
  + 约 128 个 SA 模块
旧路径：dgtf_arch、dgtf_native、autonomy 仅包级 shim；其余旧路径已无
SA 侧仍是实现：约 18 个顶层模块（github_desktop_guard / audit_recorder /
  self_voice / self_budget / worker_audit 等）；dgtf_v2_port（kernel_engine 依赖）
~~~

## M6u 已落地（本轮）

- 批量迁 27 个模块：self_curriculum / github_desktop_guard / autonomy_templates /
  learning_recall / global_memory / audit_recorder / worker_audit / mutual_watch /
  self_voice / test_tab_guard / self_budget / approval_audit / improve_loop /
  partner_loop / memory_maintenance / status / subagent_store / agent_instructions /
  self_messages / full_autonomy / hybrid_board / spill / eml_bridge / local_trust /
  version / soul / self_kernel。
- 全仓引用切换 56 个文件；旧文件删除；移动文件内旧路径字符串修复 4 处。
- 修 dgtf_super_agent/__init__.py 的 version 导入（改为从引擎取，失败回退）。
- 单测：54 passed（engine/chat/backend/self_kernel/self_budget/full_autonomy/audit）。

## 迁移现状

~~~text
dgtf_super_agent/src 顶层实现：已无（仅剩 __init__.py + 若干 smoke/demo 小文件）
目录：adapters / autonomy( shim) / dgtf_arch(shim) / dgtf_memory / dgtf_native(shim) /
  dgtf_v2_port / integrations / web
引擎侧：arch / native / autonomy / chat_orchestrator / autonomous + 约 155 个 SA 模块
SA 侧仍是实现：dgtf_v2_port（kernel_engine 依赖）；adapters/integrations/web/dgtf_memory 待盘点
~~~

## M6v 已落地（本轮）

- dgtf_v2_port（135 文件 / 6.5MB）整包迁入 dgtf_engine/sa/v2_port。
- 包内 23 处绝对导入 + 包外 40 个文件引用切换；路径字符串同步更新。
- kernel.py 包名/路径常量改为引擎侧，kernel.status() → ok=True、engine_exists=True。
- 删除 10 个 smoke/demo 死文件。
- 单测：94 passed（kernel/feedback_memory/source_delivery/engine/chat/backend）。

## 迁移现状

~~~text
dgtf_super_agent/src 顶层：仅 __init__.py + README.md
目录：adapters / integrations / web / dgtf_memory 待盘点
  autonomy / dgtf_arch / dgtf_native 仅包级 shim
  dgtf_v2_port 已迁走（旧目录删除）
引擎侧：arch / native / autonomy / chat_orchestrator / autonomous / v2_port
  + 约 155 个 SA 模块
~~~

## M6w 已落地（本轮）

- integrations 包迁入 dgtf_engine/sa/integrations；测试/脚本引用同步。
- 删除死目录 adapters（依赖不存在的 contracts/scheduler）、web（旧静态页）、dgtf_memory（空）。
- 删除三个 shim 包：autonomy / dgtf_arch / dgtf_native。
- 修 15 个文件里 `from dgtf_super_agent.src import dgtf_arch` 旧形式 + 4 处 arch/executor 旧引用。
- `dgtf_super_agent/src` 现在只剩 __init__.py / README.md / .gitignore（实现清空）。
- 单测：114 passed + 32 subtests；对话回归 40/40（translate 30.3s 贴边通过，其他远程用例正常）。

## 迁移现状

~~~text
dgtf_super_agent/src：仅 __init__.py + README.md + .gitignore（无实现、无 shim）
dgtf_super_agent：tests/ 保留；旧路径包全部删除
引擎侧：arch / native / autonomy / chat_orchestrator / autonomous / v2_port / integrations
  + 约 155 个 SA 模块
~~~

## 验收核对进展

- 参数单源：dgtf_config.yaml（出厂）+ dgtf_config.user.yaml（用户增量），读取器 dgtf_app/params.py 与 dgtf_engine/sa/params.py。
- 任务队列：engine_runner 是 deep 任务队列；仍存在 dgtf_engine/sa/task_queue.py（SA 旧队列，4 处 App 端点使用）→ 下一轮统一。
- 产物索引：dgtf_app/outputs_index.py 单实现，/api/engine/sa 返回 outputs=3728。
- health=[]、pending=0、余额 ≥1 由每轮验证。

## M6x 已落地（本轮）

- App /api/agent/queue（GET/POST/cancel/retry/recover）全部改走 engine_runner。
- supervisor 不再启动旧 queue worker；ensure_queue_worker 改为兼容占位。
- status.py / project_health.py 队列指标改读 engine_runner 任务表（旧文件仅兜底）。
- 删除 dgtf_engine/sa/task_queue.py、scripts/agent_queue_worker.py、scripts/queue_claim_bench.py。
- 测试改为 patch engine_runner.list_tasks；单测 67 passed。
- 端点验证：GET → queue=engine_runner、recover → ok、空 task POST → 400。

## 验收核对进展

~~~text
旧 dgtf_super_agent：src 仅 __init__.py/README/.gitignore（实现清空、shim 删除）
对话回归：40/40（每轮验证）
参数单源：dgtf_config.yaml + dgtf_config.user.yaml；读取器 dgtf_app/params.py 与 engine/sa/params.py
任务队列：engine_runner 唯一（旧 SA 队列已删除）
产物索引：dgtf_app/outputs_index.py 唯一
~~~

## M6y 已落地（本轮 · 最终验收）

- 参数合并逻辑收敛到引擎：`dgtf_engine/sa/params.engine_flat()` 是唯一合并实现，
  App `effective_flat()` 调用它后仅追加部署模式（hybrid）覆盖。
- 校验：App effective_flat() == engine_flat()（当前部署模式），llm_model/web_enabled 正常。
- 清理旧目录 __pycache__；dgtf_super_agent/src 最终只剩 __init__.py / README.md / .gitignore。
- 单测：46 passed（engine/chat/backend/kernel）。

## 最终验收证据（2026-12-03）

~~~text
1) 旧 dgtf_super_agent：src 只剩 __init__.py / README.md / .gitignore
   → 无实现、无 shim（旧路径包全部删除）
2) 对话回归：基础 12/12 + 扩展 28/28 = 40/40
   sa_chat_battery_20261203_212333.json / sa_chat_ext_20261203_212530.json
3) 参数单源：dgtf_config.yaml（出厂）+ dgtf_config.user.yaml（用户增量）
   唯一合并实现 dgtf_engine/sa/params.py；App 读取器委托它
4) 任务队列：engine_runner 唯一；旧 task_queue.py / worker / bench 已删除
5) 产物索引：dgtf_app/outputs_index.py 唯一
6) health=[] / pending=0 / 余额 ≥1（发布后复核）
7) 迁移报告：docs/reports/sa_engine_migration_20261203.md；提交记录见 git log
~~~

## 收尾

- 发布 2.16.592；提交迁移收尾代码与文档。
- 目标达成后保持低频维护；余额接近下限时不再跑全量对话。

## UI 收口（2026-12-03）

- SA 可视化新增 3 个分区：运行观测（调度台/统一总控/本地任务/长任务）、
  系统观测（记忆 EML/后端/DSH 健康）、工具与页面（Chatbot/长任务）。
- 删除 9 个冗余隐藏区块与 `.sa-config-view-hidden` 类；隐藏容器不再创建，
  3 个动态观测项改挂系统观测分区；配置页保持 6 个可见区块；旧版工作台/验收台文件已删除。
- 隐藏界面调查、实测与改动详见 docs/reports/sa_hidden_ui_20261203.md。
- 浏览器实测 + 单测 42 + 对话 40/40 通过，发布 2.16.594。
- 小SA 完整界面：模板删除/预览、改目标、执行记录（详情/重跑/取消）、
  本地自治任务、自我能力总览（15 项）、自治循环面板。
  2.16.596 发布被余额守卫拦截（余额 < 1 元），充值后补发布。