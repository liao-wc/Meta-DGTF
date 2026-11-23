# App 总守护（SA 自主层）

> 生效日期：2026-11-19 · 角色：`app_chief_guardian` · 归属：Super Agent 自主层
> 定位：**App/DSH 健康与可用性的第一责任人**；不是质量、证据、审批的最终裁判。

## 1. 它是什么

SA 自主层原本的 `guard` 只在 `AutonomyLoop.tick()` 里运行；目标队列没有 pending 时循环退出，
守护随之停摆。总守护改造把它拆成**独立常驻的 guard-only daemon**：

```text
app_service_supervisor.py（外部看守，10s）
  └─ 若总守护心跳过期 → 拉起 autonomy_daemon.py --guard-only
       └─ autonomy.guard.supervise（每 15s）
            ├─ App /api/health → 挂了按冷却重启（headless）
            ├─ DSH 健康 → 挂了按冷却重启
            ├─ 11 层架构异常 → 生成显式修复目标
            └─ 写 guard.json / guardian_heartbeat.json / guard_events.jsonl
App（server.py） ── 另起目标循环（app_repair=False，不能重启自己）
```

职责边界：

- **负责**：App/DSH 存活、健康探测、受控重启、重启风暴退避、架构异常转目标、状态与事件可审计；
- **不负责**：选目标、改策略、跑目标、评分/发布、人工签署、审批、密钥、静默改代码。
- **覆盖范围（2026-11-19 扩展）**：App / DSH / 11 层之外，还观测本地服务
  （BGE 8771、LLM 8772、shim 8773、TSA 8788）、常驻 worker（agent_daemon、
  app_supervisor、mission_worker、rag_embed、tsa_lan、总守护自身）、mission 队列与
  claim 锁、App 版本/完整性证据、磁盘余量；快照在 `sensors.project`、heartbeat 与
  `app_system_check` 的“项目全域健康”检查中可见。
- **worker 语义**：mission_worker 按需启动、空闲退出，空闲时锁文件里是旧 pid 属正常；
  只有队列 `queued>0` 且 worker 不在时才报 `mission_worker_needed`；
  `.claim.lock` 是常驻 OS 锁（msvcrt/fcntl），内容旧 pid 不作为异常；
  mission owner 用 OpenProcess（STILL_ACTIVE）判活，mission_worker 用常驻文件锁，
  不再因 safe-delete 失败留下僵尸锁。
- **按需拉起**：项目健康出现 `mission_worker_needed`（queued>0 且 worker 不在）时，
  总守护安全拉起一个 mission_worker（120s 冷却，OS 锁防重复）。
- **Selenium 证据进全域健康**：restarts 组件带 selenium_procs；扫描 15min 内
  命中 driver 报 `selenium_automation`(low)；系统检查总守护详情
  automation=headless/selenium/bge。
- **1h 外部重启分账**：guard 记录 external_pid_change_history 与
  external_pid_changes_1h；项目 health restarts 组件与系统检查总守护详情同步展示，
  区分外部重启与总守护自身重启。
- **自动化证据进全域健康**：restarts 组件带 headless_count/bge_procs/
  automation_scan_age_s；扫描 15min 内命中无头浏览器报 `headless_automation`(low)，
  BGE 进程>2 报 `bge_duplicate`(low)，项目健康/总守护异常同步可见。
- **动作闭环扫描**：只要仍有 open 的 guardian 动作，即保持 5min 低频归因扫描
  （即使 flapping/BGE/headless 已清），使 30min 静默自动关闭能真正触发；
  动作全部关闭后扫描停止。
- **归因扫描触发扩展**：即使 flapping 已清，只要上轮 headless>0 或 BGE 进程>2 仍继续扫描，
  直至重复/自动化消失；避免重复实例证据与动作长期陈旧。
- **自适应归因频率**：上次扫描命中 headless 时，下一次扫描间隔缩到 60s（否则 300s），
  提高抓到外部短时自动化的概率；BGE 重复实例同时写 open 动作
  `guardian:bge_duplicate`。
- **外部动作进全域健康**：actions 组件暴露 open_external/签名/最老年龄；
  open guardian 动作报 `external_automation_action`(low)，超过 1h 报
  `external_automation_unresolved`(med)；动作年龄兼容 at 字段。
- **动作自动闭环**：外部 headless/BGE 重复条件消失 **30min** 后，总守护自动把对应
  open 动作置 done（resolved_by=guardian_auto，事件 action_auto_resolved）；复现时重新创建。
- **外部自动化升级为改进动作**：检测到 headless 即写 `improvement_actions.jsonl`
  的 open 动作（signature=guardian:headless_automation，带 pids/parents，同 signature
  仅一条），供 SA/人看到并停止外部会话或授权限流；总守护不自行终止其它会话进程。
- **无头浏览器父进程归因**：扫描到 headless 时补父进程名/命令行（只多查 1 次），
  告警里能直接看到是哪个 shell/DSH 会话拉起的；系统检查“App 总守护”详情带
  automation=headlessN/bgeN。
- **限流动作静默闭环**：外部风暴 1h 未再出现（last_restart_hot_seen 超 1h）时，
  自动关闭 restart_rate_limit 动作（事件 restart_rate_limit_quiet_resolved）；
  若风暴复现会重新创建。
- **限流动作自动闭环**：每 5min 检查 server.py 是否含
  `DGTF_RESTART_LIMIT/rate_limited/restart_rate_limit` 标记；App 实现限流后
  自动关闭 `guardian:restart_rate_limit` 动作（事件 restart_rate_limit_implemented）。
- **重启风暴升级为限流动作**：1h pid 变化≥8 且无法自解时，写 open 动作
  `guardian:restart_rate_limit`（1h 冷却），建议给 /api/app/restart 加 1h 限流
  并停止外部 Selenium 会话，供 SA/发版流程接手。
- **Selenium driver 归因**：自动化扫描按可执行文件名匹配 msedgedriver 进程
  （避免扫描命令自身含关键字自命中），
  state 暴露 selenium_procs/selenium_drivers；仅 driver 在跑也会写
  headless_automation 动作，便于定位外部 Selenium 会话。
- **自动化归因扫描**：flapping 时每 5min 只读扫描无头浏览器进程与 BGE 实例数，
  发现即告警 `headless_automation` / `bge_duplicate`（30min 冷却），
  state 暴露 headless_count/bge_procs/automation_scan_ts。
- **前端刷新回归测试**：test_frontend_version_refresh 固定 app.js 自动 reload
  marker 与 index 缓存串，防回退；系统检查总守护详情带 busy 重试数。
- **风暴期版本进入延后**：app_flapping/1h pid 变化≥8 时，新版本检测只记
  version_deferred_to（事件 auto_enter_version_deferred），不额外加重启；
  外部 Stop/Start 也会载入新版本，等风暴清后再由总守护进入。
- **同版本后端变更也自动进入**：/api/app/version 的 backend_changed=true
  （版本号不变）时同样安全重启加载新后端；pending kind=backend，确认条件为
  backend_changed 变 false，避免“同版本”误判已进入。
- **busy 短退避**：进入新版本时若 App 有任务在跑（409/busy），只退避 30s 重试
  （version_busy_retries 计数，事件 auto_enter_version_busy），不把进入推迟 5min。
- **版本进入确认**：POST 成功只置 version_enter_pending；下一轮 current==to
  才计入 version_enters 并重置证据冷却（事件 auto_enter_version_ok），600s 未到
  记 auto_enter_version_timeout，避免“请求成功=已进入”的假计数。
- **进入后证据立即刷新**：版本进入成功后重置 app_version 证据刷新冷却
  （last_version_entered_at），下一 tick 即刷新证据，版本漂移不停留 10min。
- **进入后前端自动刷新**：版本 current 变化（总守护自动进入新版本）时页面自动
  `location.reload()` 一次；仅前端缓存变化时按 build_stamp 自动刷新一次后隐藏提示，
  避免“进入新版本后还要手点刷新”；index 缓存串用 *-refresh1 强制载入新 app.js。
- **版本自动进入**：每 60s 查 App `/api/app/version`；`latest != current` 且
  `available` 时按 300s 冷却 POST `/api/app/restart`，让 App 进程重启进入新版本；
  busy/失败退避，state version_enters/version_latest_seen，事件 auto_enter_version。
- **重启风暴规则兜底**：`app_flapping` 或 1h pid 变化≥8 时，App 刚 down 的
  前 **8s** 总守护不抢跑（让外部重启动作先完成）；超过宽限仍由总守护恢复，
  避免双启动竞争。
- **动态节拍**：正常 15s；项目 high 异常（project_ok=False）10s；degraded/App down 5s；
  flapping 期间 5s（更快抓到外部重启父进程）；心跳记录 next_interval；
  low 异常（熔断/证据过期）不改变节拍。
- **App health busy**：App health 的 `dsh_web/dsh_headless` 检查失败且 GUI 在运行
  时，归为 `health_busy=true/busy_checks`，不再报 `app_health_degraded`；
  失败项里含非 DSH 检查时仍按真失败处理。
- **DSH busy vs down**：App `/api/dsh/health` 非 ok 但 DSH GUI 进程在运行
  （`DeepSeek Harness.exe`）时，sensors 归类 `state=busy/ok=true/busy=true`
  （保留 `app_state`）；只有 GUI 不在才报 `dsh_down` high，不再因用户会话忙
  反复生成“恢复 DSH 执行端”目标。
- **DSH 巡检错误分历史/当前**：`last_error` 仅在 pending 存在、下一轮已到期或巡检
  停滞时算当前失败（`error_active`）；pending 为空且下一轮未到期时视为历史
  （`last_error_historical`），不再报 high、不再反复创建修复目标。
- **App 内部健康覆盖**：`/api/health` 的 ok、local_chain.ok、checks 失败项、
  warnings 数、stale 进入 `sensors.app`/全域快照；local_chain 降级、
  health 失败/检查项失败报 med，stale 报 low。
- **BGE 兜底**：项目健康报 `bge_down`、App 正常且 rag_embed worker 不存活时，
  总守护拉起 `dgtf_app/rag_embed_service.py`（离线环境、日志 `chief_bge.log`，
  600s 冷却）；worker 存活/模型加载中不重复启动。
- **TSA 兜底**：项目健康报 `tsa_down`、App 正常且 tsa_lan worker 不存活时，
  总守护复用 `dgtf_app.tsa_autostart.ensure_lan_tsa` 拉起 8788（日志
  `chief_tsa.log`，600s 冷却）；worker 存活时不重复启动。
- **TSA 兜底实测（2026-11-19 17:12）**：杀掉 TSA pid 2496 后调用
  `_default_tsa_launcher`，约 3s 内 8788 恢复（新 pid 27860，日志
  `chief_tsa.log`），验证兜底 launch 路径可用；guardian 自动触发路径由
  `bge/tsa_down + worker 不存活` 单测覆盖。
- **TSA 自动触发实测（2026-11-19 17:38）**：杀掉 TSA 27860 + 总守护 3288，新守护首轮
  项目快照即见 `tsa_down` → 触发 `repair_tsa`，8788 恢复（pid 24364，
  `tsa_repairs=1`），证明自动触发路径端到端可用（不止 launcher）。
- **本地服务兜底冷却收紧**：LLM 300s、BGE 180s、TSA 180s；BGE 掉线后最多 3min
  即重试（此前 10min），配合防重复探针避免重复加载。
- **BGE 健康超时放宽**：8771 健康检查 5s（模型加载/重复实例竞争时 2.3s 级延迟
  不再误报 bge_down/worker_down）。
- **rag_embed worker 判活**：BGE 由 App/守护/外部会话拉起时不一定刷新
  `rag_embed.pid`；8771 端口在听即判 worker ok（note=port_open），避免
  pid 文件旧导致 `worker_down` 假红。
- **BGE 防重复启动**：兜底前先按命令行查 `rag_embed_service.py` 进程；已有进程
  （模型加载中/App watchdog 刚拉起）时不再重复拉起，避免多次加载模型导致 8771
  长时间不可用；本次实测发现 App+守护同时拉起 4 个 BGE 进程，已加此门。
- **BGE 自动触发实测（2026-11-19 17:50）**：杀掉 BGE 8771 + 总守护，新守护首轮
  项目快照即见 `bge_down` → 触发 `repair_bge`，约 12s 内 8771 恢复
  （新 pid 28376，RAG_EMBED_READY，`bge_repairs=1`）。
- **本地 LLM 兜底**：项目健康报 `local_llm_down` 且 App 正常时，总守护直接拉起
  8772（离线环境、日志 `dgtf_memory/chief_local_llm.log`，300s 冷却）；
  BGE/TSA 仍由 App 侧 watchdog 管理。
- **DSH 状态适配**：sa_subsystems 覆盖 dsh_guard（tick/错误/pending）、
  dsh_recovery（last ok/reason/age/history）、dsh_current_pin；失败恢复报
  `dsh_recovery_failed`(med)，guard tick 超 25h 报 `dsh_guard_stale`(low)。
- **SA 新子系统适配**：`sa_subsystems.py` 覆盖 workflow_job_history/live、
  team_tasks、jobs、subagents、context policy、agent_console config、spill、
  approvals；stale/failed/invalid 分别报 `workflow_stale`(med)、
  `workflow_failed`/`team_tasks_stale`/`jobs_stale`/`subagents_stale`/
  `approvals_pending`/`spill_large`(low)、`context_policy_invalid`/
  `sa_config_invalid`(med)。
- **改进动作覆盖**：`improvement_actions.jsonl` 的 open/done 与最老 open 年龄进入
  全域快照；open>20 报 `actions_backlog`(low)，最老 open>7d 报 `actions_stale`(med)。
- **队列覆盖**：`super_agent_queue.json` 的 queued/running/done/error 与最老
  queued 年龄进入全域快照；queued>0 且最老 >600s 报 `queue_stalled`(med)，
  queued>20 报 `queue_backlog`(low)。
- **巡检自动闭环+安全提案修复（App 2.15.97）**：总守护巡检每 10min 调
  `/api/agent/autopilot/action {"action":"cycle"}`（App 侧后台线程），执行安全提案
  自动确认/修复与周期学习/审视；高风险仍留人工；状态 autopilot_cycles/事件 autopilot_cycle。
- **App 开关绑定（App 2.15.96）**：App「Super Agent守护」按钮同时控制 DSH 守护与
  SA 总守护：关闭写 `autonomy/STOP`，开启清 STOP 并恢复/拉起 guard-only daemon；
  `GET/POST /api/sa/chief_guardian` 提供状态与启停，`/api/dsh/guard` 响应带
  `chief_guardian`；UI 按两者合并状态显示。
- **启动链证据自动保鲜**：boot_readiness 证据过期（fresh=false）时，总守护
  只读重跑检查（6h 冷却，事件 refresh_boot_readiness，state boot_checks），
  不让启动链证据长期失真。
- **启动链只读就绪检查**：`scripts/boot_readiness_check.py` 只读检查 App/ supervisor/
  chief/脚本/STOP/开机启动项与目标，写 `docs/boot_readiness_latest.json`；
  当前启动项为 VBS（autonomy_daemon）+ LNK（launcher.py），app_boot/guard_boot 均 True。
- **重证据 2h 保鲜**：app_audit/ui_audit 阈值与刷新冷却对齐系统检查（2h），
  系统检查“总守护”详情新增 version_enters/latest。
- **重证据自动刷新**：app_audit 过期时后台跑 `app_full_check.py`（同时刷新
  ui_audit），12h 冷却；app_version 漂移刷新冷却缩短到 10min，跟随并发发版。
- **失败证据快速重试**：证据文件 ok=false（非 stale）时，30min 冷却而非原 6h/12h，
  让瞬态失败的 app_audit/outputs 等尽快重算恢复。
- **轻证据 2h 保鲜**：outputs_audit / proposals_self_review / proposals_reassess /
  file_integrity
  过期阈值与刷新冷却对齐到 **2h**（与系统检查提示一致），减少证据过期告警。
- **快速证据自动刷新**：app_version（含 version_drift）、outputs_audit、
  proposals_self_review、file_integrity 证据过期或版本漂移时，总守护后台只读重算
  （每项 6h 冷却、每 tick 最多一项，事件 `refresh_evidence`/state evidence_refreshes）。
- **证据覆盖**：app_version / file_integrity / app_audit / outputs_audit /
  proposals_self_review / fast_gate / engine_header / app_selftest / acceptance /
  ui_all_views / ui_audit / boot_readiness 的 ok 与新鲜度都进入全域快照；过期报
  `evidence_stale`，失败报 `evidence_failed`（low）。
- **自检 mission 确定性执行**：`source=guard` 且 goal 含“启动自检”的 mission 在
  mission_worker 中直接走 `deterministic_check`（本地检查 App/DSH/队列/待办动作/
  版本/测试，零模型调用）；旧的“连续失败熔断”已退役，历史 blocked 记录不再阻塞新自检。
  项目健康 `mission_circuit_open` 仅反映历史 blocked（本次已关闭）。

## 2. 接管与让位规则

- 总守护心跳（`guardian_heartbeat.json`）新鲜（≤90s）且进程存活 → `app_service_supervisor`
  **让出 App 重启权**，只做 90 秒兜底和“总守护不在线时拉起总守护”的看门人；
- 总守护不在线/心跳过期 → supervisor 恢复原有重启逻辑；
- 用户写 `dgtf_memory/autonomy/STOP` → 总守护停止重启动作（仍写心跳标记 `stopped`），
  supervisor 也不再拉起它；`--resume` 后恢复。

## 3. 稳定性台账

每次 tick 记录并对外暴露：

- `app_pid` / `app_pid_changes` / `app_uptime_s`：PID 变化即记一次 `app_pid_changed` 事件
  （即使短暂 downtime 没被健康检查抓到，外部重启也会被记账）；
- `app_outages` / `last_outage_s` / `app_down_since`：可观测 downtime 的次数与时长；
- `degraded`：连续重启失败进入降级，30 分钟才再试；
- **DSH GUI 不重启**：仅当 DSH 端口不通且 GUI 未运行时才尝试重启；GUI 在用
  （sensors.dsh 不一定带 port_ok）时只记 `dsh_gui_running`，不再每 5 分钟产生
  一次 `gui_running` 失败事件。
- **端口感知**：健康探针超时 8s；若 8765 端口仍开着（`app_port_open=true`），
  只记 `app_busy_ticks` 并等待 supervisor 的 18-tick 卡死判定，**不**拉起第二个
  App；只有端口真正关闭才重启，避免“忙 → 误判死 → 重复启动”的重启风暴。

这些字段同时出现在 guard.json、guardian_heartbeat.json、`/api/autonomy/status`
与 `app_system_check` 的“App 总守护”检查里，便于判断“App 是否被外部频繁重启”。

## 4. 退避与升级

- App 连续失败：冷却 300s→600s→1200s→2400s；
- 尝试 5 次仍失败 → `degraded=true`，改为每 30 分钟重试一次，并写 `escalate` 事件；
- App 恢复健康 → 清除 degraded/attempts，保留累计重启数；
- 所有 restart/escalate/arch 事件写 `dgtf_memory/autonomy/guard_events.jsonl`；
- DSH 重启仅在 App 健康时执行，同样受冷却约束。

## 5. 文件与命令

| 用途 | 位置 |
|---|---|
| 守护逻辑 | `dgtf_super_agent/src/autonomy/guard.py` |
| 常驻进程 | `scripts/autonomy_daemon.py --guard-only` |
| 控制面 | `scripts/autonomy_guardian.py` |
| 外部看守 | `scripts/app_service_supervisor.py` |
| 状态 | `dgtf_memory/autonomy/guard.json` |
| 心跳/租约 | `dgtf_memory/autonomy/guardian_heartbeat.json` |
| 事件 | `dgtf_memory/autonomy/guard_events.jsonl` |
| 单例锁 | `dgtf_memory/autonomy/guardian.lock` |

```bash
python scripts/autonomy_guardian.py --status   # 在线/心跳/降级
python scripts/autonomy_guardian.py --start    # 手动拉起（幂等）
python scripts/autonomy_guardian.py --stop     # 写 STOP，暂停重启动作
python scripts/autonomy_guardian.py --resume   # 移除 STOP
python scripts/app_system_check.py --repair    # 巡检：缺失时自动拉起总守护
```

开关：`DGTF_AUTONOMY_CHIEF=0` 关闭 supervisor 的“拉起/让位”；`DGTF_AUTONOMY_APP_REPAIR=0` 关闭自动重启。

## 6. 与其它守护的关系

| 守护 | 管什么 | 与总守护的关系 |
|---|---|---|
| `app_service_supervisor` | App 进程级兜底 | 看门人：拉起总守护、心跳过期才自己重启 |
| 自主层总守护 | App/DSH 健康 | **主责**：重启、退避、升级、事件 |
| SA guard `src/guard.py` | App+DSH 健康观测 | 只观测/恢复目标，不重启；由 App 的 `_dsh_guard_loop` 调用 |
| DSH guard（巡检会话） | 审计、证据、门禁、回执 | 外部制衡：审总守护是否在线、是否风暴、是否越权 |

**“总守护”指健康/可用性，不是治理权**：质量门、发布门、人工签署、密钥与不可逆操作仍由人类保留。

## 7. 验证（含 2026-11-19 13:12 实况）

- 13:12:36 supervisor 检测到 App 掉线，日志写
  `app down; autonomy chief online -> defer restart`（让位生效）；
- 总守护随即记录 `app_down` → `restart_app`（attempt 1，pid=19324）→
  `app_pid_changed`（1164→19324）→ `app_up`（outage_s=15.7）；
- guard.json：`app_restarts=1、app_pid_changes=1、app_outages=1、last_outage_s=15.7、degraded=false`；
- App 全检 ok=true（55 项，fails=[]）；系统检查 ok=true（总守护 online=true，
  app_pid=19324，uptime/pid_changes 可见）；
- 总守护新拉起的 App 的 stdout/stderr 落 `dgtf_memory/chief_app_out.log` 与
  `chief_app_err.log`，为下一次掉线保留 traceback（上一实例是外部启动，日志缺失）。

## 8. 验证命令

- `dgtf_super_agent/tests/test_autonomy_supervisor.py`：角色/租约、重启风暴降级、恢复清零；
- `dgtf_super_agent/tests/test_chief_guardian_supervisor.py`：supervisor 让位/兜底、心跳过期判定；
- 手工：杀总守护进程 → `app_service_supervisor.py --once` 自动拉起（实测 pid 13428）；
- `app_system_check.py`：新增“App 总守护（SA 自主层）”检查 + `--repair` 自动拉起；
- 当前实测：`online=true / role=app_chief_guardian / app_ok=true / degraded=false`。

## 9. 外部重启归因（2026-11-19）

- **flapping 告警**：进入 flapping 时除事件外写 `dgtf_memory/autonomy/alerts.jsonl`
  （kind/severity/detail/source），state 记录 `alerts_total/last_alert_ts`；
  持续 flapping 每 30 分钟再写一次 `app_flapping_sustained`（pid_changes_1h>=8
  时 high），退出 flapping 仍写 `app_flapping_clear` 事件。
- **重启过热风险**：全域健康在 `pid_changes_1h>=8` 时追加 `app_restart_hot`
  （high，project_ok=False），4~7 次仍为 `app_flapping`(med)。
- **App flapping 指标**：state/heartbeat 记录最近 1h 的 `app_pid_changes_1h` 与
  `app_outages_1h`；1h 内 pid 变化 ≥4 或 outage ≥2 标记 `app_flapping`，
  进入/退出时写 `app_flapping` / `app_flapping_clear` 事件；系统检查展示，
  全域健康在 flapping 时追加 `app_flapping`(med) 风险项。
- **延迟覆盖**：App `/api/health` 记录 `latency_ms`，>3000ms 报 `app_slow`(med)；
  BGE/LLM 健康探测记录延迟，>2000ms 报 `service_slow`(low)。
- **CPU 覆盖**：App/worker 的 `cpu_pct`（两次采样差分）进入全域快照；
  App CPU>90% 报 `app_cpu_high`(med)；heartbeat/系统检查展示
  `local_llm_repairs/bge_repairs/tsa_repairs`。
- **内存/版本覆盖**：App 与常驻 worker 的 WorkingSet（MB）进入快照；
  App>2000MB 报 `app_memory_high`(med)，workers 合计>4000MB 报
  `workers_memory_high`(low)；live App 版本与 docs/app_version_latest 不一致报
  `app_version_drift`(med)。

- guard state/status/heartbeat 增加 `external_app_pid_changes`：两次 tick 间 pid 变化，
  若 90s 内没有总守护自己的 `last_app_restart`，记为外部重启；`app_pid_changed`
  事件带 `external: true/false` 与 `last_restart_age_s`；系统检查展示
  `external_pid_changes`。

- 运行期自动归因：外部 pid 变化时总守护查询新 App 的 ParentProcessId 与父进程
  CommandLine（截断 700 字符），写入 `app_pid_changed` 事件的 `source` 与
  state `last_external_app_source`；父进程已退出时至少保留 ppid。
- PID 复用防护：父进程 CreationDate 晚于新 App 时丢弃 parent_name/parent_cmd，
  避免把复用旧 App pid 的新进程误认作父进程（已实测到该情况）。
- 16:55:26 临时在 App `/api/app/restart` 增加 caller 审计（诊断后已回滚）捕获：
  client=127.0.0.1、**User-Agent=HeadlessChrome/157.0.0.0 Edg/157.0.0.0**、
  Origin=https://127.0.0.1:8765；日志 `dgtf_memory/app_restart_caller.log`。
  证据指向**另一个会话的无头 Edge 浏览器自动化**通过 UI/JS 调用重启端点，
  不是总守护或 App 崩溃；该会话持续触发导致 1h 23 次 pid 变化/app_restart_hot。
- 15:07:01 捕获一次外部 App 重启：新 App pid 27340 的父进程是 DeepSeek Harness
  子进程 runner 调起的 PowerShell，命令显式 `Get-NetTCPConnection -LocalPort 8765` →
  `Stop-Process` → `Start-Process pythonw dgtf_app\server.py --port 8765`；
  属其它 DSH 会话/验收脚本的重启动作，不是总守护。
- 总守护只记 `app_pid_changed` 并让位，不与外部重启争抢；归因数据见
  `dgtf_memory/app_start_watch.jsonl`，诊断入口 `scripts/app_start_probe.py`
  （轮询 8765 监听 pid，变化时抓父进程命令行，默认运行 20 分钟）。
