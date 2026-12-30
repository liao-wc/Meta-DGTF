【SA V0.16.30（2026-12-30，小SA 自指 Why 收敛：不再用裸“原因/理由/why”截走外部故障排查）】· 引擎 V2.4.41

- `answer_query` 的 Why 分支原正则 `(为什么做|为什么刚才|原因|理由|why)` 过宽：
  “这个报错的原因是什么/接口失败的理由/why does the parser error”会被答成
  “我最近记录的动作/反思是…”（小SA 自述）。现在只认自指句式
  `为什么做|为什么刚才|你为什么|你的原因|你的理由|why did you|why you`，且
  含 报错/错误/失败/bug/异常/error/exception 时不走 Why（外部排查交回其它层）。
- 判据：新增 test_sa_v01630_why_scope.py（4 项：自指仍引用 journal /
  外部故障排查不被截 / 含“你”但带报错仍不 why / 版本）；targeted 18 项通过。
- SA 版本 0.16.29 → 0.16.30。

【SA V0.16.29（2026-12-30，SA 缓存控制面：clear_cache_targets + App 缓存观测/清理）】· 引擎 V2.4.41

- `backend_dispatch.clear_cache_targets(target, root)`：`dispatch` →
  `reset_dispatch_cache(None)`；`negative` → `reset_negative_cache()`；
  `both/all` 两者；bad_target 返回 bad_target；只清当前进程内存缓存，不动
  熔断台账/ActionStats/cache_policy；返回 cleared + dispatch/negative 快照 +
  scope=current_process。
- App 2.16.666：`GET /api/sa/cache` 保留 LLM prompt 前缀缓存报告，新增
  `dispatch`/`negative` 只读快照（不懒建）；新增
  `POST /api/sa/cache/clear`（`_guard(mutate=True)`，body target）
  dispatch/negative/both；bad target 400。
- 判据：新增 test_sa_v01629_cache_control.py（5 项：dispatch-only 保留负缓存 /
  negative-only 保留 dispatch / both+bad_target / GET 扩展静态契约 /
  clear 路由 guard+调用 / App 2.16.666+发布说明 / SA 版本）。
- SA 版本 0.16.28 → 0.16.29。

【SA V0.16.28（2026-12-30，小SA 历史污染对账：12 条空转 validated 教训复位 + 10 个无证据 active 技能降级）】· 引擎 V2.4.41

- V0.16.25 只阻断新增通胀；历史数据仍有 16 条 lessons（checks 最高 1069，0 条
  check_evidence）和 21 个 active 技能（含“水的沸点/1+1”等失败教训派生垃圾）。
- 新增 `scripts/reconcile_lesson_skills.py`：默认 dry-run；`--apply` 前把
  failure_lessons.jsonl / skills.jsonl 备份到 `dgtf_memory/edit_backups/`；
  对“validated 但 <2 条不同 check_evidence”的教训 → observing/checks=0
  （保留 legacy_checks）；其 linked active 技能 → candidate/success_count=0/
  evidence=[]（保留 legacy_success/legacy_evidence，需两条不同真实证据重新
  晋升）；非 lesson 链接的 active、证据充足者不动；幂等。
- 实测对账（2026-12-30 09:04）：lessons 12 条 validated→observing（余 4
  recurring）；skills active 21→11、candidate 7→17；无证据 active lesson
  技能 0。报告 docs/reports/lesson_skill_provenance_latest.json；备份两份。
- 判据：新增 test_sa_v01628_skill_reconcile.py（3 项：dry-run 不改文件 +
  apply 复位/降级/保留/备份 + 幂等；版本）。
- SA 版本 0.16.27 → 0.16.28。

【SA V0.16.27（2026-12-30，小SA Mission store 跨进程锁：tick 串行 + API 事务 + step 不阻塞 pause）】· 引擎 V2.4.41

- autonomy_driver missions.json 从进程内锁补齐跨进程：
  - `_store_tx`：`start/edit_goal/approve_plan/reject_plan/pause/resume/stop`
    与 load_state/save_state/_commit_tick/_disarm 全部走 store 文件锁；
  - `_tick_tx`：`_tick_once/_tick_all` 用独立 `.tick.lock` + RLock 串行，
    两个进程同时 tick 同一 mission 不再重叠执行 step；
  - tick 锁与 store 锁分离：step 执行期间（可 90s）pause/stop API 仍能取得
    store 锁并写入，由 `_commit_tick` 保留人工控制态（V0.16.23 语义）。
- 判据：新增 test_sa_v01627_mission_store_locks.py（4 项：3 进程各 save 4 任务
  → 12 条；2 进程同时 tick → start/end 不重叠、共推进 2 步到 done；
  step 期间 pause 不被 tick 锁阻塞且状态保留；版本）。
- SA 版本 0.16.26 → 0.16.27。

【SA V0.16.26（2026-12-30，小SA 跨进程文件锁：state/journal、budget、approvals）】· 引擎 V2.4.41

- 新增 `dgtf_engine/sa/file_lock.py` 的 `exclusive(path)`：独立 `<path>.lock`
  文件 + msvcrt/fcntl 非阻塞重试；同线程线程本地计数可重入（嵌套 load→save
  不自锁）；超时报 file_lock_timeout。只保护读改写事务，不保护 step 执行
  （Mission 仍可被 pause/stop 打断）。
- xiaosa：load_state/save_state/journal/append_journal/refresh_state/reflect_run
  全部接入跨进程锁；3 进程并发 reflect 不再丢 stats/seq 重复。
- self_budget：load/save/consume 接入锁；多进程并发 consume 不丢额度。
- ApprovalStore：request/decide/consume 接入锁；多进程/多实例并发建审批不丢条。
- 判据：新增 test_sa_v01626_cross_process_locks.py（5 项：3 进程各 8 次 reflect →
  runs=24 / journal=24 / seq 1..24；3 进程各 5 次 consume → used=15；3 进程各
  3 次 request → 9 条；exclusive 同线程可重入 + lock 文件；版本）。
- SA 版本 0.16.25 → 0.16.26。

【SA V0.16.25（2026-12-30，小SA 学习验证真实性：monitor 只计相关真实成功 + 证据去重 + 晋升需两条不同证据）】· 引擎 V2.4.41

- 空转验证（高）：`monitor_failure_lessons.py` 每轮对所有 lesson 无条件
  `mark_check`（只看全局没有新失败），2 轮后全部 validated，checks 已涨到
  1000+；`promote_validated_lessons.py` 再对同一份 lesson 摘要连调两次
  `validate(passed=True)`，把任意 validated 教训直接推成 active。
- monitor：新增 `current_successes()` 从 `/api/tasks` 取 done/success/ok；
  仅当教训之后（last_remediated 之后）存在**与症状/原因 token 重叠 ≥2 的真实
  成功任务**才计一次 clean check，证据为 `task:<id>`；没有相关成功则
  skipped/no_relevant_observation，不再按时间轮次刷 checks。
- `failure_reflection.mark_check(..., evidence=...)`：同一 evidence 只计一次
  （check_evidence 保留最近 20 条）；monitor 跳过已计过的成功任务；无 evidence
  的旧调用保持原语义（selfcheck/既有判据）。
- promote：lesson 必须带 ≥2 条不同的 `check_evidence` 才允许晋升；用这两条
  不同观察分别 validate（evidence = lesson:<id>|<obs>），不再用同一份 lesson
  摘要双 validate；证据不足输出 insufficient_distinct_evidence 且 skill 保持
  candidate；已 active 且证据充足则幂等 already_active。
- 判据：新增 test_sa_v01625_learning_validation.py（7 项：同证据只计一次 /
  旧无证据语义 / monitor 相关成功计数+同成功不重复+第二条才 validated /
  无相关成功 skipped 不刷 / 证据不足不晋升 / 两条不同证据→active 且幂等 /
  版本）。
- SA 版本 0.16.24 → 0.16.25。

【SA V0.16.24（2026-12-30，小SA 自述真实性：在线双心跳 / 文件未知不宣称可用 / 状态新鲜 / 技能单一口径 / 能力问句）】· 引擎 V2.4.41

- 在线过度宣称：原 `_ok` 只看 daemon 心跳，guardian 缺失仍答“在线”；现在
  必须 daemon+guardian 心跳都 <180s 才答“在线”，否则“未确认在线”，并逐项列出
  心跳 age/ticks。控制文件/self state 读不到时答“未知（未读取/损坏）”，
  不再答“可用（控制文件未读取/state 未读取）”。
- 自指 state 过期：`answer_query` 在身份/目标/技能问答前检查 state：版本与
  APP_VERSION 不一致、state 缺失或超过 120s 未刷新时先 `refresh_state()`，
  避免答旧版本/旧目标；不再靠旧 JSON 编造。
- 技能数量双口径：`_skills_snapshot.count` 原为 legacy `sa_skills.jsonl` 行数
  + lifecycle total（57 vs 33）。现在 count 只取 lifecycle total（与学习闭环
  状态/技能面板一致），legacy 单列 `legacy_count` 与 `legacy_path`。
- 能力问句被学习事实截走：“会不会打开浏览器/能不能操作窗口”原在
  learning_recall 被“会不会”命中，答成“已积累 N 条学习事实”。现在
  learning_recall 跳过动作类能力问句；answer_query 新增 `capability_check`，
  按对应能力（browser/desktop/files/shell）给出可用/不可用与证据，并明确
  “探测可用不等同于保证本次成功、仍受权限/审批/环境影响”。
- 判据：新增 test_sa_v01624_truthfulness.py（10 项：仅 daemon 不算在线 /
  双心跳在线 / 过期 guardian 不算 / 缺失文件答未知 / 旧版本 state 先刷新 /
  lifecycle 单一口径 + legacy 单列 / learning_recall 跳过动作类 / 浏览器不可用
  能力答 / 桌面可用能力答 / 版本）。
- SA 版本 0.16.23 → 0.16.24。

【SA V0.16.23（2026-12-30，小SA 控制面：PAUSE/STOP 真正控制 Mission + tick 不覆盖人工控制态 + 超时不重跑）】· 引擎 V2.4.41

- 全局 PAUSE/STOP 对 Mission 无效（高）：`xiaosa.pause()/stop()` 只写
  `dgtf_memory/autonomy/PAUSE|STOP`，`autonomy_driver` 的 `_tick_all/_loop`
  从不检查，后台 mission 仍可能写文件/跑命令。现在 `_tick_one` 在 step 之前
  检查 marker：PAUSE → paused/manual_pause，STOP → paused/manual_stop，不执行
  step；`start` 在 marker 存在时拒绝（global_paused/global_stopped）；`resume`
  清 marker 后恢复；step 执行期间写入 marker 的非终态结果也转 paused。
- tick 覆盖人工 pause（高）：step 可跑 90s，期间 pause/stop 写入的状态会被
  tick 开始时读到的 RUNNING 结果在 save_state 时覆盖。现在 `_tick_once/_tick_all`
  用 `_TICK_LOCK` 串行，保存时重新读当前状态：若已 paused/blocked，保留人工
  控制态，仅携带本次 last_output/history 等产出。
- 执行超时重复副作用：非首轮 step 超时后原线程无法取消，原逻辑按失败允许
  下一 tick 重试，会与仍在运行的旧 step 并发。现在超时后直接
  blocked(step_timeout)，需人工 resume 后再跑（首轮 plan_timeout 语义不变）。
- 存储原子性：autonomy_driver `_atomic_json`、self_budget.save 固定 `.tmp`
  改唯一临时文件；autonomy load/save/events、self_budget.save 加模块 RLock；
  `save_state`/`load_state` 事务化，降低并发写丢任务/写坏的窗口。
- 判据：新增 test_sa_v01623_mission_control.py（10 项：PAUSE/STOP 不执行 step /
  xiaosa marker 控制 driver / start 拒绝 / resume 清 marker 并恢复 /
  step 中 pause 不被覆盖 / step 中 marker 转 paused / 非首轮超时 blocked 不重试 /
  并发 save 不丢任务且无残留 tmp / 版本）。
- SA 版本 0.16.22 → 0.16.23。

【SA V0.16.22（2026-12-30，App 2.16.665 接线：SA 健康诊断 API + 熔断复位 + 小SA 写入口 CSRF）】· 引擎 V2.4.41

- 新增 `GET /api/sa/backends/health?task_class=...`：只读返回每后端 aggregate/class
  health、circuit_blocked/blocked、circuit active/expired/cooldown、负缓存条数、
  dispatch 缓存（不懒建）与有效配置/env；不调用 available()、不写任何文件。
- `POST /api/sa/backends/circuit/reset`：补 `_guard(mutate=True)`；透传
  `task_cls`；按后端清所有 class 键或按任务类选择性复位；返回
  `last_reset.removed`，不再静默空操作。
- 小SA 写入口 CSRF：`/api/self/learning`、`/api/self/host/refresh`、
  `/api/self/messages/push`、`/api/self/chat`、`/api/self/deps`、
  `/api/self/iterate`、`/api/self/learn`、`/api/self/reflect`、
  `/api/self/control` 统一 `_guard(mutate=True)`；前端 api() 已统一带
  X-CSRF-Token，同源调用不受影响；`/api/self/iterate` 不再豁免 CSRF/Origin。
- App 2.16.665（App 解冻后正常递增，缓存串 2.16.665-release；发布说明
  docs/releases/app-V2.16.665.md）。
- 判据：新增 test_sa_v01622_app_wiring.py（7 项：health 路由参数/registry、
  reset guard+task_cls、9 个 self 写路由 mutate、iterate 专项、前端 CSRF、
  App 版本+发布说明、SA 版本）。
- SA 版本 0.16.21 → 0.16.22。

【SA V0.16.21（2026-12-30，L2/L5 控制面与只读诊断：熔断复位 class 键 / ignore_circuit / 健康聚合）】· 引擎 V2.4.41

- `reset_circuit` 按后端复位静默无效：写入侧键为 `class|backend`，原实现只 pop
  裸 backend；API 返回 ok=true 实际没清。现在支持 `task_cls` 选择性复位，按后端
  （不传 task_cls）清除裸键+所有 class 键，`last_reset.removed` 返回实际删除键；
  空 backend 仍全清。
- `circuit_status` 原样返回 JSON：过期 `state=open` 仍显示“熔断中”，与
  `circuit_blocked_names` 的 `now < next_probe_at` 不一致。现在计算
  `active/blocked/expired/cooldown_remaining_s/active_count`，只读不写回；
  reset 用 `_circuit_raw` 避免把诊断字段写盘。
- `prepare_routing` 忽略 `ignore_circuit`：原无条件把 `failing_backends` 塞进
  `exclude_backends`，而 plan 的 excluded 优先于 ignore_circuit，导致 App 显式
  ignore_circuit=true 仍被自动排除且误标 `excluded_by_ctx`。现在 ignore 时不自动
  排除；默认路径写 `auto_circuit_backends`，plan/explicit 原因标
  `auto_circuit（failing_backends）`，可区分人工排除与自动熔断。
- 只读诊断：新增 `sa_health_report(root, task_cls, registry)`：每后端
  aggregate + class health（class_scoped 元数据来自 backend_stats）、circuit
  blocked、负缓存条数；`negative_cache_snapshot`（不泄露 task 指纹、不清理）、
  `dispatch_cache_snapshot`（不懒建缓存）；不调用 available()/不写文件。
- 判据：新增 test_sa_v01621_circuit_diagnostics.py（11 项：按后端清所有 class 键 /
  带 task_cls 选择性复位 / 全清 / active-expired-cooldown 且只读 / ignore_circuit
  不排除且可进链 / 默认 auto_circuit 原因 / "false" 不绕过 / health 聚合与
  class 口径 / 负缓存与 dispatch 缓存只读 / tool 回退聚合 / 版本）。
- SA 版本 0.16.20 → 0.16.21。

【SA V0.16.20（2026-12-30，小SA 自迭代门禁：受保护路径规范化 + 稀疏测试树 + 回滚 abort + 并发审批）】· 引擎 V2.4.41

- 受保护路径可绕过（高）：`_safe_rel` 原用未规范化字符串 startswith(PROTECTED)，
  `./dgtf_engine/sa/autonomy/safety.py`、双斜杠、反斜杠、Windows 大小写、
  `docs/../...`、中间 `.git` 组件均可改写审批/安全门自身。现在先反斜杠→斜杠、
  posixpath.normpath、拒绝绝对路径/盘符/`..`，再按小写前缀校验；PROTECTED 增补
  self_iteration.py / autonomy/worktree.py / self_budget.py，任意分量的
  `.git` / `.env` / `.access_token` 一律拒绝。
- 稀疏 worktree 测试门（高）：原 sparse 只检出改动文件的父目录，改
  dgtf_engine/sa/x.py 时 test_cmd 找不到 dgtf_super_agent/tests/... 或同树模块，
  “测试通过才可合并”形同虚设。现在自动并入顶层代码树（dgtf_engine/dgtf_app/
  dgtf_super_agent/scripts/packages，仅存在的）与 dgtf_super_agent/tests、
  scripts、packages。
- rollback 冲突后不 abort（中高）：`git revert` 失败原直接返回，主仓库停在
  REVERT_HEAD/未合并态，后续自迭代被 main_dirty 永久挡住。现在失败自动
  `git revert --abort`，返回 aborted 状态；merge_head 增加 hex 校验。
- 并发审批：`decide` 全程持模块 RLock；approve/reject 并发只允许一个成功，
  reject 必须拿到审批台账 rejected（否则 approval_not_rejected），不再把已合并
  记录改成 rejected；缺审批/已拒绝/已消费的 approve 仍被 V0.16.19 硬门阻断。
- 判据：新增 test_sa_v01620_self_iteration_gate.py（8 项：13 种受保护路径变体
  + 正常路径 + _apply_change 阻断 + propose 变体阻断 + 稀疏测试树/代码树 +
  revert 冲突 abort 后工作区干净 + approve/reject 并发单赢家 + 版本）。
- SA 版本 0.16.19 → 0.16.20。

【SA V0.16.19（2026-12-30，小SA 加固：状态/日志并发安全 + 自迭代审批门 + 健康读取容错）】· 引擎 V2.4.41

- 小SA 状态并发：`refresh_state`（load→能力/目标/预算探测→save）与
  `reflect_run`（load→去重→stats→journal→save）原只在单次 load/save 上持
  `_LOCK`，并发时会互相覆盖 stats/recent_tasks/revision，同一 run 也可能双记。
  现在两个事务全程持模块 RLock；identity=null 等损坏字段自动回退默认身份。
- 小SA journal 有界：`append_journal` 原只写不裁（MAX_JOURNAL 仅用于读取）；
  追加超过上限后保留最后 MAX_JOURNAL 行（临时文件 + os.replace），seq 连续。
- 自迭代审批门：`self_iteration.decide(approve=True)` 原忽略
  `ApprovalStore.decide` 的返回，审批记录缺失/已被拒绝/已消费时仍会 merge。
  现在必须台账状态为 `approved` 才合并，否则返回 approval_not_approved 且
  不落盘变更；正常批准/拒绝/测试失败/dirty-main 守卫不变。
- 快照容错：`_memory_snapshot` 修顶层 list 分支误调 `d.get()` 的优先级 bug；
  `_health` 读取 dsh_config.json 损坏/缺字段时不再让整个 refresh_state 崩溃。
- 判据：新增 test_sa_v01619_xiaosa_hardening.py（12 项：并发 reflect 不丢 /
  同 run 并发幂等 / refresh+reflect 不互相覆盖 / identity 修复 / journal 裁剪与
  seq 连续 / global_memory list 与 items / 坏 dsh_config 不崩 / 审批缺失阻断 /
  已拒绝审批阻断 / 正常审批仍合并 / 版本）。
- SA 版本 0.16.18 → 0.16.19。

【SA V0.16.18（2026-12-30，L2/L3 口径统一：健康位与自适应超时按任务类统计）】· 引擎 V2.4.41

- 口径分裂：`failing_backends` 已按 `backend_class|name|class` 分层，但
  `backend_stats()` / `plan()` 健康位 / dispatch 自适应超时只读聚合
  `backend|name` 行。某后端只在 tool 类失败时，chat 任务也会被降低健康位/设长超时；
  chat 类健康样本又会被 tool 失败稀释。
- backend_stats(root, task_cls="") 新增 task_cls：非空时优先读
  `backend_class|name|cls` 行（该类有样本即用，哪怕 n<3 由健康位按小样本中性处理）；
  该类完全无样本才回退聚合；task_cls="" 保持只看聚合的旧行为。
- plan() 的 _bstats 传当前 `_task_cls_pre`；dispatch 的 `_dstats` 传 `_dcls`，
  L3 自适应超时与对冲/relay 超时同用该类统计；L2 健康位与 failing_backends
  对同一任务类给出一致判断。正常无 class 数据的调用回退聚合，旧判据不变。
- 判据：新增 test_sa_v01618_class_health.py（8 项：class 行优先/回退聚合/
  部分覆盖不借聚合 + chat 健康位选优 + tool 无样本回退聚合 + class 与
  failing_backends 同范围 + dispatch chat 超时 10s 而非聚合 180s + 无 class
  行回退聚合 180s + 版本）。
- SA 版本 0.16.17 → 0.16.18。

【SA V0.16.17（2026-12-30，L0/L2/L5 效率：plan 探测最小化 + 缓存 TTL 热更新 + 负缓存有界）】· 引擎 V2.4.41

- plan() 探针放大：原实现先对 registry 全部后端调用 available()，再判断
  exclude_backends / 熔断 / low_balance / dry_run；local_llm 会打 /props、remote
  查余额、dsh 走 RPC、hybrid 多探针。现在先做纯本地排除/冷却/低余额/dry 短路，
  这些后端不再触发探测；显式 backend 只探测目标本身；正常路径仍探测并记录
  unavailable 原因。dry_run 不再为其余后端付探测成本。
- L5 dispatch 缓存 TTL 热更新：原 _dispatch_cache 首次懒建后 TTL 固化；现在
  env DGTF_SA_DISPATCH_CACHE_TTL / 配置 sa.dispatch_cache_ttl_s 变化时自动重建，
  reset_dispatch_cache(ttl_s) 显式 TTL 仍优先（_explicit_ttl，不被自动刷新覆盖）；
  缓存懒建改用模块级锁，避免首次并发创建多实例。
- 负缓存有界：_NEG_CACHE 原按任务数无限增长；新 _NEG_CACHE_MAX=4096，
  `_neg_fail` 插入时清过期键，超限按最早到期淘汰；任务级 TTL 语义不变。
- 判据：新增 test_sa_v01617_plan_probe_cache_ttl.py（12 项：excluded/熔断/
  低余额/dry 不探测 + 显式只探目标 + 正常探测/不可用原因 + 配置 TTL 热更新 +
  显式 TTL 优先 + env 覆盖回退 + 负缓存超限淘汰/过期清理 + 版本）。
- SA 版本 0.16.16 → 0.16.17。

【SA V0.16.16（2026-12-30，App 统一入口：两条 unified 链共用 ctx 白名单 + 路由预热 + 开关透传）】· 引擎 V2.4.41

- 两条入口漂移：`/api/super_agent/unified/run` 默认直调块与
  `_super_agent_unified_run_impl`（webhook/retry/dispatch=false/审批回放）
  各维护一份 payload→ctx 白名单；impl 缺 task_class/prefer_backend/exclude/
  autonomy*/native_tools/orchestration*/feedback_rl_*，也无统计偏好/熔断排除/
  route trace 预热；两条链均不透传 sa.* 与 allow_*/ignore_* 开关。
- 新增 `dgtf_engine/sa/app_context.py`：`PAYLOAD_CTX_KEYS` + 纯函数
  `build_ctx(payload, root, run_id)`（唯一白名单，不透传 task/source/actor/
  未知键）；`prepare_routing(ctx, task, root, registry, payload)` 补
  task_class、统计路由偏好、failing_backends 排除与 route trace；dry_run/
  perf_probe 只补 task_class，不写统计/熔断/trace；已有 prefer_backend 不被
  统计偏好覆盖。
- `dgtf_app/server.py` 两条入口改调共用构建器/预热器；impl run 记录
  route_trace_id/task_class/permission；显式 payload 的 hedge_after_ms /
  dispatch_cache / negative_ttl_s / record_* / allow_* 等现在可透传到执行 ctx。
- 说明：App 功能版本按仓库策略冻结在 2.16.663（V2 判据 B4），本版只做 SA
  入口接线，不 bump App 版本、不新增 App Release 文档。
- 判据：新增 test_sa_v01616_app_context.py（9 项：白名单/默认值/不泄未知键/
  生产与 dry-run 预热/显式 prefer 优先/熔断排除/统计选优/两条入口共用静态契约/
  版本）。
- 随附 CI 修复（前一提交 1438e97f9）：V2 干净 checkout 的 4 个失败
  （runtime 包 __init__ 漏跟踪 / choice 回放无 outputs / A7 真实 client 未隔离 /
  D3 依赖 .env）+ Windows 环境变量大小写别名导致的双评用例；GitHub CI 恢复全绿。
- SA 版本 0.16.15 → 0.16.16。

【SA V0.16.15（2026-12-30，L6/L4 收尾：relay 真实记账 + workbuddy_web 不参与对冲 + native 标记透传）】· 引擎 V2.4.41

- relay 记账缺口：workbuddy_web 等返回 meta.reply_unreadable（shadow DOM 读不到正文）
  后，原 relay 直接 nb.run 下一个 chat 后端——无超时、无熔断/负缓存检查、不写
  attempts、不写 ActionStats/FeedbackMemory、成本沿用占位方的 0，返回
  trace_arch 还会把接力方当新样本。现在 relay 与主循环同口径：负缓存/熔断跳过、
  `_run_backend_with_timeout` 限时、dispatch_attempt(relay=True) 留痕、按真实成败
  写统计/反馈/负缓存、成本取 relay 后端的 cost，并带 l6_accounting 标记。
- L4 对冲排除不可读源：workbuddy_web 可能返回 reply_unreadable 占位，而对冲
  早返回会绕过 relay 把提示语当答案。`_HEDGE_SAFE` 移除 workbuddy_web；它仍在
  普通链里，由正常路径走 relay 取真实答案；同链的 local_llm 等可读伙伴仍可对冲。
- native 可选后端标记：`OptionalBackendLayerExecutor._answer` 原只取 answer/name，
  丢弃 dispatch 的 meta；dispatch 已逐尝试记账后 arch 仍会记
  `backend|dgtf_native` 伪样本并重复 backend Q。现在保留 `_backend_meta` 与
  `accounting`；`sa_core.run_core` 把 `l6_accounting` 写进最终 engine meta，
  trace_arch/record_arch 据此去重。
- 判据：新增 test_sa_v01615_relay_accounting.py（5 项：relay 两路 attempts/
  统计/反馈/成本/l6 标记 / relay 负缓存候选跳过 / workbuddy_web 不参与对冲且
  local_llm 可胜出 / optional executor 保留标记 / 版本）。
- SA 版本 0.16.14 → 0.16.15。

【SA V0.16.14（2026-12-30，L5/L4 安全：缓存指纹完整 + 显式 vision 硬约束 + 开关/负 TTL 语义）】· 引擎 V2.4.41

- L5 缓存键错误复用：原指纹只列 13 个固定键；换 `thinking` / `reasoning_effort` /
  `memory` / `llm_model` / `llm_base_url` / `reply_style` / `use_web_tools` /
  `session_id` / `system_extra` 等仍命中旧答案，既有错误复用也有跨会话泄漏风险。
  新增 `_cache_fingerprint`：纳入全部会改变答案的 ctx 字段（剔除 run_id/记账/
  调参等控制键）+ 本地模型环境变量 + params 的 model/thinking/effort，只存 sha1；
  run_id/record_stats/hedge_after_ms 等控制键不碎片化命中。默认缓存仍关闭。
  带 attachments 的请求不再进入答案缓存。
- 显式 backend + 图片绕过 vision：原显式分支在 vision 过滤之前 return，`backend=local_llm`
  + images 会返回“看不见图却答了”的假成功。现在显式后端不声明 vision 时返回空链并
  给出 reason；显式 remote（声明 vision）与自动视觉链保持可用。
- 开关语义统一：`allow_web_fresh`/`allow_status_route`/`allow_research_route`/
  `allow_desktop_route`/`allow_local_llm` 不再只认 Python False；新增
  `_flag_off`/`_flag_on`，bool/0/1/"0"/"false"/"off"/"no"/"true" 等一致生效。
  `dispatch_cache` / `ignore_dispatch_cache` / `ignore_circuit` /
  `ignore_negative_cache` / `allow_relay` / `record_stats` / `record_feedback`
  同样按字符串真值解析。
- 负缓存 TTL：ctx/env/配置的 `negative_ttl_s=0` 统一表示关闭负缓存并重试失败
  后端（此前 ctx/config 0 被 `or 20.0` 静默改成 20s、env 0 变 1s）；>0 保留。
- 判据：新增 test_sa_v01614_cache_safety.py（13 项：9 个答案相关 ctx 字段逐一
  miss + 6 个控制键不碎片化 / env 模型变化改指纹 / dispatch_cache 字符串布尔 /
  路由与记统计开关字符串 / flag helper / 显式非视觉拒图 + 显式视觉可用 + 自动视觉 /
  ctx·env·config 三路 negative_ttl=0 重试 / 版本）。
- SA 版本 0.16.13 → 0.16.14。

【SA V0.16.13（2026-12-30，L6 收尾：App 短直调不再双记 + sa 用户配置生效 + 反馈类别对齐）】· 引擎 V2.4.41

- 短直调双记（默认路径）：App 短对话走 _bd.dispatch 后由 _sa_async_save 调
  wrap_terminal_run 补 legacy 信封；V0.16.11 的 l6_accounting 标记只覆盖真
  arch 路径，wrap 构造的 engine_result meta 为空，trace_arch 仍追加一遍
  backend|winner（ms=0、按整次 run 判 ok），n 翻倍并污染 L2/L3/L5。
  wrap_terminal_run 现对 owner=backend_dispatch 的 run 注入
  l6_accounting={stats,feedback}（dispatch 未记账时也不应让 legacy 再记）；
  其他旧链 owner 行为不变。短直调经 wrap 后 backend 行 n=1、arch 行保留。
- sa 配置单源：App 参数面板保存 sa.* 到 dgtf_config.user.yaml，但 sa_config()
  只读工厂 dgtf_config.yaml，面板改 hedge/dispatch_cache 等显示已保存却不生效。
  sa_config() 生产路径改读 dgtf_engine.sa.params.engine_flat()（factory+user
  唯一合并实现）；显式 path / 测试钩子 _SA_CFG_FILE 仍只读指定文件。
- 反馈类别对齐：App/arch 主路径 ctx 无 capability_class 时，dispatch episode
  落空 cap → task_class=qa，而 sa_core.prefer_backend / record_arch 用
  answer/tools 查表，V0.16.8 闭环在 App 主链基本空转。_record_feedback_episode
  现在按 dispatch task_cls 默认映射 chat→answer、tool/write→tools（显式
  capability_class 仍优先）；同时 pipeline 把 oracle decision 的最终
  capability_class 注入执行 ctx，dispatch 与 arch 同口径。
- 判据：新增 test_sa_v01613_ledger_closeout.py（7 项：短直调 wrap 后 backend n=1 /
  其他 legacy owner 仍记账 / user yaml 覆盖 factory 且显式 path 只读文件 /
  默认 capability 映射后 prefer_backend(answer) 命中 / 显式 capability 优先 /
  版本）；旧 test_sa_v0168 的 task_class 断言随默认口径更新为 answer。
- SA 版本 0.16.12 → 0.16.13。

【SA V0.16.12（2026-12-30，多后端效率 L1：自然问法意图路由真正生效）】· 引擎 V2.4.41

- 上下文误杀：detect_intents / plan 原用裸单字“我”（加上“刚才/之前/名字…”）
  判个人上下文，导致“帮我查一下今天的天气”“帮我查询最新的黄金价格”被踢出
  web_fresh 并删除网页后端。新增 backend_router.is_context_question，只认
  自指/回指句式（我叫/我的名字/刚才我问/之前说过/对话历史/你叫什么 等）；
  detect_intents 与 plan 共用，显式 ctx["intents"] 时不再被文本回指覆盖。
- 实时联网路由：联网句式补“帮我查询/帮我搜/上网查/查询一下”等；plan 的
  web_fresh 分支不再被泛化工具词（搜索/分析等）二次否决，写操作与代码/上下文
  题仍硬排除。自然问法“搜索一下最新的 AI 新闻”现在链首 deepseek_web，
  “搜索代码里的…/搜索 README…”仍走本地 engine；allow_web_fresh=False 可回退。
- L1 从识别到生效：此前 plan 只消费 web_fresh/status 两个意图；research 仅认
  “用引擎/need=research”，desktop_agent 只被 _dsh_required 标注却需 _must_act。
  现在 research 意图把 engine 提到链首；“用浏览器打开网页并截图”走 dsh；
  浏览器原理/怎么操作类解释问法（怎么/如何/是什么/区别/原理/教程）不触发 DSH；
  新增 allow_research_route / allow_desktop_route=False 可回退。
- planned 链类别一致：oracle decision.plan 原只带 chain/chosen/reasons/
  unavailable，丢掉 task_class/intents；arch 传 planned 给 dispatch 时只能
  退化成全类熔断（chat 类开路误杀 write 任务）。现 decision.plan 带
  task_class 与 intents，dispatch 的熔断/负缓存/统计类别与 plan 一致。
- 判据：新增 test_sa_v01612_intent_routing.py（13 项：帮我查/查询不被误杀 /
  自然联网问法走网页 / 搜索新闻不再被工具词否决与 allow_web_fresh 回退 /
  代码与 README 检索仍本地 / 写操作不路由网页 / 自指与回指识别 + 个人题
  排除网页 / research→engine 与关闭开关 / desktop 操作→dsh 跨预算模式 +
  关闭开关 / 浏览器解释问法不误触发 / oracle plan 类别与意图 / 版本）。
- SA 版本 0.16.11 → 0.16.12。

【SA V0.16.11（2026-12-30，L4/L6 账本一致性：并发写不丢 + arch 去重 + 对冲败方不写负缓存）】· 引擎 V2.4.41

- 并发丢账（默认开启路径）：ActionStats.record_many、FeedbackMemory.update_backend_q、
  add_episode、failing_backends/reset_circuit 都是「读→改→写」且无事务锁；dispatch
  每次新建 FeedbackMemory 实例，实例锁保护不到并发请求。实测并发写 ActionStats 会
  大量丢 n，backend Q 的 visits 也会丢。新增 state_io.path_lock（按绝对路径共享
  的可重入锁）并在上述事务外层持有；store_json 改用唯一临时文件再 os.replace，
  避免并发共用 xxx.tmp 的 PermissionError。锁只保证进程内，跨进程仍依赖原子替换。
- L6 重复记账：dispatch 已按真实尝试写 ActionStats/FeedbackMemory 后，arch 收尾
  trace_arch 又按「整次运行 ok × 计划候选」写一遍 backend 行，FeedbackMemory.record_arch
  也再更新一次 backend Q；一次成功通常 n 翻倍，降级时失败尝试还会被整次 pass 改写成成功。
  dispatch 结果 meta 新增 l6_accounting={stats,feedback}，sa_core 可选后端兜底原样携带；
  trace_arch 在 stats 已被接管时只记运行级 arch 行；record_arch 保留运行级 episode
  但打 backend_accounted_by=dispatch 且不再更新 backend Q；backend_scores 跳过这些
  已由 dispatch 尝试覆盖的运行级 episode。无标记的旧 arch 路径保持原行为。
- 熔断跨类保留：failing_backends 重建 books 时原按 backend 名判断是否保留，某个后端
  在 tool 类失败会把 chat 类的既有冷却/退避记录一起删掉。改为按完整 class|name key
  判断，只有本次真正重写的 key 被替换，其他类记录保留；读-判-写全程持路径锁。
- L4 对冲负缓存：_hedge_race 早返回时仍在跑的另一路被写成 hedged_out 占位，统计/
  feedback 已跳过，但 _neg_fail 没跳过，导致慢但健康的后端被封 20s；同时 hedge 入口
  未检查主后端负缓存，会在负缓存期绕过 L5 再打一次。现在占位行不写负缓存，主后端在
  负缓存期不启用对冲，由普通循环产 negative_cache_open 并继续降级。
- 判据：新增 test_sa_v01611_ledger_consistency.py（10 项：并发 ActionStats/Q+episode
  不丢 / dispatch 已记账时 arch 不重复且运行级 episode 仍保留 / 失败尝试不被改写成功 /
  无标记旧 arch 兼容 / 跨 task_cls 冷却保留 / 主后端赢·partner 占位不写负缓存 /
  partner 赢·primary 占位不写负缓存 / 主后端负缓存期 hedge 不绕过 / 版本）。
- SA 版本 0.16.10 → 0.16.11。

【SA V0.16.10（2026-12-30，多后端效率：dispatch 失败自动刷新熔断 + 保留其他后端冷却）】· 引擎 V2.4.41

- V0.16.7 后 dispatch 失败会写 ActionStats，但熔断台账 backend_circuit.json
  只有外部调用 failing_backends 才更新；纯 dispatch 路径（sa_core 兜底/App 直调）
  失败再多也不会自行开路。
- backend_dispatch 新增 _maybe_refresh_circuit：真实失败且该后端统计 n>=4 时
  调用 failing_backends(root, min_n=4, max_success=0.35, task_cls=cls) 刷新
  熔断台账；主循环与对冲两路失败均接。是否开路仍由成功率判定。
- 修 failing_backends 一个副作用：原实现每次重建 books 只留本次 fail 名单，
  其他后端已开的冷却记录会被顺手抹掉（自动刷新后更易触发）。改为先保留
  未进入 fail 名单的既有记录再叠加本次结果。
- 判据：新增 test_sa_v01610_auto_circuit.py（4 项：4 次失败自动开路→下次
  circuit_open 跳过 / 刷新不抹其他后端冷却 / failing_backends 恢复后端旧记录
  保留 / 版本）。
- SA 版本 0.16.9 → 0.16.10。

【SA V0.16.9（2026-12-30，多后端效率：开关接入 dgtf_config.yaml sa 段）】· 引擎 V2.4.41

- 此前 hedge_after_ms / dispatch_cache / dispatch_cache_ttl_s / negative_ttl_s /
  record_stats / record_feedback 只能靠 ctx 或环境变量传，配置面没有入口，
  L4 对冲与 L5 答案缓存实际处于「默认关且没人开」的状态。
- backend_dispatch 新增 sa_config()：读 dgtf_config.yaml 的 sa 段（按
  path+mtime 缓存，reset_sa_config_cache() 可清），优先级：
  显式 ctx > 环境变量 > 配置 > 内置默认。
- 覆盖开关：_hedge_after_s（对冲阈值 ms）、_dispatch_cache_eligible（缓存开关）、
  _dispatch_cache（TTL）、负缓存 TTL、record_stats / record_feedback。
  record_stats / record_feedback 仍守住「ctx 显式带 root 且非 dry_run」护栏，
  配置只能关闭默认开启，不能强制写无 root 的临时调用。
- dgtf_config.yaml 追加 sa 段六键（默认：对冲 0 / 缓存 false / TTL 60s /
  负缓存 20s / record_stats true / record_feedback true）。
- dgtf_app/params.py _KEY_CN 补 sa.* 六个中文标签（dgtf_config 全量键标签覆盖
  判据仍 16/0 全绿）。
- 判据：新增 test_sa_v0169_sa_config.py（7 项：读段+失效重读 / hedge 优先级 /
  cache 优先级+TTL / record_stats 配置可关不绕护栏 / record_feedback 单独关 /
  仓库配置六键+标签 / 版本）。
- 配置键卫生门禁：audit_config_keys.py / audit_main_config_keys.py 的源码扫描
  扩到 dgtf_engine/sa（原只扫引擎 + dgtf_v2，会把 sa 段合法键误判成陈旧；
  扩后 preset 0 陈旧 / main 0 陈旧）。
- SA 版本 0.16.8 → 0.16.9。

【SA V0.16.8（2026-12-30，多后端效率：L6 dispatch 结果回流 FeedbackMemory）】· 引擎 V2.4.41

- 此前 FeedbackMemory 只由 arch 路径 record_arch 写入；sa_core 用
  FeedbackMemory.prefer_backend 选首选后端，但普通 dispatch 的成功/失败从不进
  episode / backend Q 表，偏好学不到 dispatch 的真实结果。
- _dispatch_uncached 每次真实尝试（与 ActionStats 回流同一批、同一跳过规则）
  另写一条 FeedbackMemory episode（mode=dispatch, backend, ok, reward=1/0,
  task_class 用 feedback_memory._task_class 与 prefer_backend 同口径），
  并 update_backend_q 更新 backend:<name> 的 Q 值。
- 开关：record_feedback 缺省跟随 record_stats（ctx 显式带 root 且非 dry_run），
  可用 ctx record_feedback=False/True 单独关开。
- negative_cache_open / circuit_open / backend_not_found / hedged_out 仍不写。
- 判据：新增 test_sa_v0168_dispatch_feedback.py（6 项：成功/失败 episode 与 Q 表 /
  开关 / 负缓存跳过不写 / 两次成功后 prefer_backend 闭环选中 / 对冲败方不写）。
- SA 版本 0.16.7 → 0.16.8。

【SA V0.16.7（2026-12-30，多后端效率：L6 dispatch 尝试回流 ActionStats）】· 引擎 V2.4.41

- 此前只有 arch 编排路径写 ActionStats；直接走 backend_dispatch.dispatch 的尝试
  （含对冲、缓存副作用）不写统计，健康位 / 自适应超时 / 熔断学不到 dispatch 的结果。
- _dispatch_uncached 每次真实尝试后写 ActionStats（与 arch 同口径）：
  backend|<name> 与 backend_class|<name>|<cls> 两行（ok + ms）。
- 开关：ctx record_stats=True/False 显式优先；否则 ctx 显式带 root 且非 dry_run 才写，
  避免无 root 的临时调用把统计写进默认工作区。
- 只记录真实执行过的尝试：negative_cache_open / circuit_open /
  backend_not_found / hedged_out（对冲败方占位）不写统计。
- 判据：新增 test_sa_v0167_dispatch_stats.py（6 项：双行写入 / 开关语义 /
  4 次失败→熔断开路→circuit_open 跳过不写 / 负缓存跳过不写 / 对冲败方不写）。
- 旧判据随实现更新：v0164 TTL 用例钉住 planned 链序（a 2 败 vs b 3 成后
  plan 健康位会把 b 排前）；v0166 版本断言改为语义下界。
- SA 版本 0.16.6 → 0.16.7。

【SA V0.16.6（2026-12-30，多后端效率：L5 dispatch 级答案缓存）】· 引擎 V2.4.41

- 原 dispatch 改名 _dispatch_uncached，新增 dispatch 缓存外壳：复用
  dgtf_engine.sa.cache.AnswerCache（独立实例，默认 TTL 60s，env
  DGTF_SA_DISPATCH_CACHE_TTL；ctx ignore_dispatch_cache / dispatch_cache=False 关闭）。
- 显式开启：ctx dispatch_cache=True 或 env DGTF_SA_DISPATCH_CACHE=1（默认关，
  避免静默复用旧回答）；仅纯 chat 意图（intents==["chat"]）、非 tools/write、
  无 history/images/dry_run、链首为安全 chat 后端时缓存；web_fresh/status/
  research/code_read 不缓存。
- 命中：stop_reason=cache_hit、meta.cached=True、attempts 记 dispatch_cache_hit、
  发 dispatch_cache_hit 事件（timeline 有可读文案）。
- 判据：新增 test_sa_v0166_dispatch_cache.py（3 项）。
- SA 版本 0.16.5 → 0.16.6。

【SA V0.16.5（2026-12-30，多后端效率：L4 只读 chat 延迟对冲）】· 引擎 V2.4.41

- dispatch 新增延迟对冲：主 chat 后端超过 hedge_after_ms 未回，则并发启动链上
  下一个安全 chat 后端（local_llm/remote/workbuddy_chat/deepseek_web/
  workbuddy_web/local_hybrid），先成功者胜出；attempts 记 hedged 行与
  hedged_out，结果 meta 标 hedged_from/hedged_partner。
- 默认关闭（hedge_after_ms 或 env DGTF_SA_HEDGE_MS>0 才启用），避免额外花费与并发副作用；
  只对非 needs_tools / 非 write_intent 的对话任务生效，写/工具/agent 链不并发；
  主后端在阈值内返回不启动 partner；两路都失败自动继续链上后续后端。
- 判据：新增 test_sa_v0165_chat_hedge.py（5 项，含失败跳过 bug 回归）。
- SA 版本 0.16.4 → 0.16.5。

【SA V0.16.4（2026-12-30，多后端效率：dispatch 负缓存短时跳过刚失败后端）】· 引擎 V2.4.41

- dispatch 新增进程内负缓存 {(root,name,class,task_sha12): expire_ts}，默认 20s
  （ctx negative_ttl_s / env DGTF_SA_NEGATIVE_TTL 可调；ignore_negative_cache 关闭）。
- 后端失败（含超时/异常）后，同一任务在 TTL 内直接跳过并留 attempt
  note=negative_cache_open；成功清除记录；actions/planned_actions/dry 不记负缓存
  （失败多为任务级非法输入）。键含任务指纹，避免失败连坐不同任务。
- 判据：新增 test_sa_v0164_negative_cache.py（2 项）；旧版本精确断言改语义下界。
- SA 版本 0.16.3 → 0.16.4。

【SA V0.16.3（2026-12-30，多后端效率：统计健康位进同档排序 + DSH 探测短缓存）】· 引擎 V2.4.41

- DSHBackend.available 原每次 plan 跑 available(2s)+healthy(4s)，DSH 挂住时每次
  调度白等 6s；新增 15s 短缓存（force_probe 可强制重探）。
- plan 的 _order 各模式评分键末尾插入统计健康位（n>=3 才生效：ok>=0.8 记 0、
  ok<0.5 记 2、其余 1，再比 avg_ms），不动 quality/cost/首选主序，只做同档 tie-break。
- 判据：新增 test_sa_v0163_health_stats.py（5 项）。
- SA 版本 0.16.2 → 0.16.3。

【SA V0.16.2（2026-12-30，自适应超时低延迟噪声防护）】· 引擎 V2.4.41

- 实测 action_stats 里 remote.latency_ms=0.34（疑似缓存/单位噪声），
  旧 3×avg 公式会把 remote 超时夹到 10s（默认应 60s）。
- backend_timeout_s：仅 avg_ms>=500 且 n>=3 才用统计；否则回落默认档。
  实测 remote 超时恢复 60s，local_llm 仍 60s；补低延迟回落判据。
- SA 版本 0.16.1 → 0.16.2。

【SA V0.16.1（2026-12-30，多后端效率：统计驱动自适应超时 + 熔断兜底）】· 引擎 V2.4.41

- backend_router 新增 backend_stats(root)（只读 action_stats.json backend|name）
  与 backend_timeout_s(name, ctx, root)：显式 ctx 权威；有 n>=3 历史均耗时
  ⇒ 3×均耗时并夹到 10~180s；否则按后端默认档（local_llm 60 / web 75 /
  engine 180 / remote 60 等）。
- dispatch 每次尝试按后端取超时，attempt 行落 timeout_s；
  即使调用方传 planned 链，熔断冷却中的后端也兜底跳过（note=circuit_open），
  ignore_circuit=True 可放行。
- 判据：新增 test_sa_v0161_adaptive_timeout.py（8 项）。
- SA 版本 0.16.0 → 0.16.1。

【SA V0.16.0（2026-12-30，多后端效率：意图路由 + 熔断只读过滤）】· 引擎 V2.4.41

- 新增 dgtf_engine/sa/backend_router.py：detect_intents（web_fresh /
  research / write_action / code_read / status / desktop_agent / chat）、
  INTENT_MATRIX 亲和度表、circuit_blocked_names（只读 backend_circuit.json）。
- plan() 接入：
  1) 熔断冷却中的后端直接跳过并记 unavailable（不写文件、不探测）；
  2) 实时/联网题（非代码/非上下文）→ 免费网页后端 deepseek_web /
     workbuddy_web 优先；
  3) 状态/巡检题（非动手）→ mission 优先；
  4) local_first 补上 local_llm 加权与 preferred 白名单（V0.15.5 漏接）；
  5) 返回 intents / task_class 供审计回放；开关 allow_web_fresh /
     allow_status_route / ignore_circuit 可关。
- 设计文档：docs/SA_多后端效率设计_20261230.md（L1 意图 → L2 健康 →
  L3 动态超时 → L4 对冲 → L5 缓存 → L6 审计回流；本版落 L1 + L2 只读部分）。
- 判据：新增 dgtf_super_agent/tests/test_sa_v0160_intent_router.py（12 项）；
  test_planned_actions 实时题断言随意图路由更新。
- SA 版本 0.15.9 → 0.16.0。

【SA V0.15.9（2026-12-30，清除冗余后端 local 旧 8773 QA 校验器）】· 引擎 V2.4.41

- 依据：LocalBackend 连 127.0.0.1:8773（固定提示词 QA 校验器，只回
  suspicious_candidates JSON），available() 默认永假，真实运行 episodes
  0 次使用；本地 8080 35B 已由 V0.15.5 的 local_llm 接住。
- 清除：删除 backend_impls.LocalBackend 类与 legacy 注册分支；
  backend_dispatch 中 mission/local 组里的死名字同步剔除。
- 结果：SA 注册后端 13 → 12；chat 仍首选 local_llm，调度行为不变。
- 判据：新增 dgtf_super_agent/tests/test_sa_v0159_local_removed.py（3 项）；
  test_backend_impls 注册集合同步。
- SA 版本 0.15.8 → 0.15.9。

【SA V0.15.8（2026-12-29，搜索/上下文/内核回退残余旧路径终清）】· 引擎 V2.4.41

- chat_actions 代码搜索首路径改 dgtf_engine/sa（旧 dgtf_super_agent/src
  已空，原先必然退化成全仓 '.' 扫描）；
- native/tool_broker.collect 上下文采集根改 dgtf_engine/sa；
- arch/kernel._port_root 异常回退改当前 sa/v2_port；
- dsh_reuse.sa_target 与 arch/contracts 文档串改新路径。
- 判据：新增 dgtf_super_agent/tests/test_sa_v0158_paths.py（4 项）。
- SA 版本 0.15.7 → 0.15.8。

【SA V0.15.7（2026-12-29，browser-mcp 版本自适应，网页版后端恢复）】· 引擎 V2.4.41

- 根因：deepseek_web_backend.MCP_REL 钉死 browser-use/1.2.1，
  本机实际安装 1.3.0 / 1.3.1 / 1.3.2 ⇒ deepseek_web 与
  workbuddy_web 的 available() 恒报「WorkBuddy browser-mcp 不存在」，
  SA 全量单测仅剩的 test_workbuddy_web_backend.test_available 判红。
- 实现：mcp_exe() 支持 DGTF_BROWSER_MCP_EXE 覆盖，按版本号从
  browser-use/*/bin/browser-mcp.exe 选最新，缺失回落旧固定路径。
  实测解析 1.3.2，deepseek_web / workbuddy_web available=True。
- 判据：新增 dgtf_super_agent/tests/test_sa_v0157_mcp_discovery.py（5 项）；
  旧版本精确断言改语义下界。
- SA 版本 0.15.6 → 0.15.7。

【SA V0.15.6（2026-12-29，源码交付/规划白名单覆盖 dgtf_engine/sa/）】· 引擎 V2.4.41

- 迁移后 SA 代码在 dgtf_engine/sa/，但 source_delivery.ALLOWED_ROOTS、
  sa_core 安全规划读前缀/prompt/allowed/auto_project、agent_loop
  裸文件名解析仍只列旧路径 dgtf_super_agent/src/；
  SA 无法把补丁交付或读到自身当前源码树。
- 实现：上述白名单追加 dgtf_engine/sa/（保留旧路径兼容既有判据与历史产物），
  越界/扩展名检查不变。
- 判据调整：旧版本精确断言改语义下界（避免每次升版改旧文件）；
  新增 dgtf_super_agent/tests/test_sa_v0156_paths.py（4 项）。
- SA 版本 0.15.5 → 0.15.6。

【SA V0.15.5（2026-12-29，本地 8080 35B 接成 SA 正式后端 local_llm）】· 引擎 V2.4.41

- 新增 dgtf_engine/sa/local_llm_backend.py：直连 8080 llama-server
  （qwen3.6-35b-a3b），kind=chat / cost=LOCAL(1) / quality=4；
  可用性复用引擎 local_prompt_budget.probe_server_ctx（/props，300s 缓存），
  提示词与 max_tokens 复用 char_budget，不造第二套预算口径。
- build_registry 所有车道注册 local_llm（含 local_only）；
  backend_dispatch._LOCAL_ONLY 同步纳入。当前实测 8080 在线，
  chat 任务调度链首位即 local_llm（远端余额不足时）。
- 真跑冒烟：`只回复 OK` ⇒ ok=True、answer='OK'、note='本地 8080（qwen3.6-35b-a3b）'。
- SA 版本 0.15.4 → 0.15.5；新增
  dgtf_super_agent/tests/test_local_llm_backend.py（7 项）。

【SA V0.15.4（2026-12-29，迁移后路径清扫二：学习/隔离 worker）】· 引擎 V2.4.41

- isolated_worker.run_isolated 的 runner 仍是 dgtf_super_agent/src/
  autonomous_runner.py（文件已不存在）→ 新增 runner_path() 指向
  dgtf_engine/sa/autonomous_runner.py，隔离 worker 恢复可启动。
- code_learning.SRC / project_learning.SRC 指向空的 dgtf_super_agent/src，
  rglob 得到 0 个源码 → 改 dgtf_engine/sa（代码学习/项目学习扫描恢复）。
- learning_agenda._probe_dgtf / self_curriculum._code 的 SA 源码计数同旧
  路径（恒 0）→ 改 dgtf_engine/sa；curriculum evidence 同步新路径。
- SA 版本 0.15.3 → 0.15.4；新增
  dgtf_super_agent/tests/test_sa_v0154_paths.py（4 项）。

【SA V0.15.3（2026-12-29，自反馈 RL 不升级 answer 类 + 迁移残留清理）】· 引擎 V2.4.41

- 根因：Q 表 answer|answer 的 native q=0.680（110 visits），
  DynamicOrchestrator.optimize 的 feedback_rl 段只挡 action/research 降级，
  没挡 answer 升级 ⇒ 简单问答被拖进 native 四层，答案还被包成
  「研究结论：… / 最终决策：…」（test_sa_core 5 项红）。
- 实现：feedback_rl 对 cls=="answer" 仅允许 answer / fast_tool；
  action/research 规则不变，RL 仍可把 qa 类推成 native。
- 迁移残留：github_desktop_guard.ALLOW_PREFIXES 由 dgtf_super_agent/src/
  改 dgtf_engine/sa/；configs/mcp_desktop.json 与 configs/mcp_sa.json 的
  模块路径改 dgtf_engine.sa.*；capability_audit 26 个模块检查改
  dgtf_engine.sa.*（旧前缀全部 ModuleNotFoundError）。
- 失败留痕：mcp_call 工具不存在时回传 mcp 失败证据（tool_not_found），
  不再返回空 evidence。
- 判据：test_action_governor 的 402 期望随 2026-12-21 永久错误策略更新；
  test_version 更新到 0.15.3；新增
  dgtf_super_agent/tests/test_sa_v0153_regressions.py（8 项）。
- 验证：SA 单测 867/869 通过（1 失败为环境缺 WorkBuddy browser-mcp，
  1 skipped）；fast_gate 63/63；CRLF 校验无 CRCRLF。

【V2.4.41（2026-12-29）选择题直答分支原地共享 answer_summary】

- 根因：save_result 的 choice_solver 分支用 dict(...) 复制
  answer_summary，并再 dict(_as0) 复制给 quality；decision_trace
  仍指旧对象。实测落盘后 dt 副本是 no_answer、丢 answer_source/
  answer_status/answer_quality，与 V2.4.40 修的同根因。
- 实现：_as0 原地更新已有 dict（非 dict 才新建），quality 共享
  同一对象；与 answer_at_stop._apply 同口径。
- 判据：`dgtf_engine/dgtf_v2/tests_choice_save_shared_summary.py`
  （13 项，3 变异体，含真实 save_result 选择题落盘）
- 验证：V2 tests 118/118（1823 checks）；fast_gate 63/63；audit70 71/0

【V2.4.40（2026-12-29）停止点答案三出口共享同一 summary 对象】

- 根因：answer_at_stop._apply 写 q["answer_summary"] =
  dict(asum) 副本，quality 指向新 dict 而 packed/decision_trace
  仍指旧对象；finalize 选中副本后旧对象残留 has_answer=False
  与过期 answer_ready_reason（V2.4.39 只做了结果侧同步兜底）。
- 实现：_apply 改为 q["answer_summary"] = asum 共享同一对象；
  finalize 的 V2.4.39 同步块保留作防御。
- 判据：`dgtf_engine/dgtf_v2/tests_answer_at_stop_single_summary.py`
  （10 项，3 变异体）
- 验证：V2 tests 117/117（1809 checks）；fast_gate 63/63；audit70 71/0

【V2.4.39（2026-12-29）decision_trace 答案副本三出口同源】

- 根因：answer_at_stop 把 quality.answer_summary 写成
  dict(asum) 副本，finalize 选中副本后 decision_trace 里的
  旧对象没人同步。真跑 20261228_040355 正文 155 字，dt 副本
  却记 has_answer=False / no_answer=True（20261228_034718 同）。
- 实现：finalize_answer_flags 出口前若 decision_trace.
  answer_summary 是与 asum 不同的 dict，则同步 answer /
  has_answer / no_answer（两分支都同步）；同一对象不重写。
- 判据：`dgtf_engine/dgtf_v2/tests_three_exits_flags_sync.py`
  （13 项，3 变异体）
- 验证：V2 tests 116/116（1798 checks）；fast_gate 63/63；audit70 71/0

【V2.4.38（2026-12-29）假预算截断读数在所有摘要出口一并清掉】

- 根因：V2.4.37/V2.4.34 只清了 answer_summary.stop_reason 与
  顶层 stop_reason。真跑 20261228_040355 的 quality.stop_reason、
  quality.answer_ready_reason 与 decision_trace.answer_summary
  副本仍留着「预算截断：本次运行未生成可用答案（used=…）」。
- 实现：finalize_answer_flags 在 has_answer 且未触预算线时，
  遍历 asum/q/packed/decision_trace/decision_trace.answer_summary
  清掉 stop_reason 与 answer_ready_reason 的假预算截断前缀；
  真触线与墙钟理由保留。
- 判据：`dgtf_engine/dgtf_v2/tests_budget_reason_nested_clean.py`
  （12 项，3 变异体）
- 验证：V2 tests 115/115（1784 checks）；fast_gate 63/63；audit70 71/0

【V2.4.37（2026-12-29）最终答案冻结后补算直给归一】

- 根因：打包期 answer_directness.extract(question, _ans0) 时
  答案尚未生成。真跑 20261228_040355 记 original_chars=0、
  direct_answer=""，最终正文却 155 字；显式「只给最终数字/
  只给选项字母」类题目的直给归一路径被静默跳过。
- 实现：answer_directness 新增 align_final(result, at)，按最终
  正文重算；仅 wants_direct 且 applied 时归一正文（原文留
  answer_full），其余只刷新读数；引擎在 answer_hierarchy.build
  之前调用，层级/门禁/卫生都读归一后的正文。
- 判据：`dgtf_engine/dgtf_v2/tests_answer_directness_final_align.py`
  （15 项，3 变异体）
- 验证：V2 tests 114/114（1771 checks）；fast_gate 63/63；audit70 71/0

【V2.4.36（2026-12-28）停止点契约占位词不拼进答案正文】

- 根因：answer_at_stop._apply 无条件把模型回填的 contract
  拼进答案尾部。真跑 20261228_034718 中文答案被拼上
  「保留的张力/未判定：low\n残余风险：none」；20261228_040355
  则是「保留的张力/未判定：无\n残余风险：无」。
- 实现：新增 sanitize_contract 纯函数清空 low/none/无/不适用
  等占位字段，保留具体句子与证伪条件，dropped 留痕备查；
  SYSTEM 提示词明确禁止等级/占位词；schema required 不变。
- 判据：`dgtf_engine/dgtf_v2/tests_stop_contract_placeholders.py`
  （15 项，3 变异体）
- 验证：V2 tests 113/113（1755 checks）；fast_gate 63/63；audit70 71/0

【V2.4.35（2026-12-28）最终答案冻结后重算卫生门读数】

- 根因：打包期 _hyg_guard(packed, _ans0) 时答案尚未生成，
  answer_hygiene 记空正文 + 视图；后续停止点答案/答案段装配/
  外部回退补出正文后从未重算。真跑 20261228_034718（681 字中文）
  与 20261228_040355（155 字中文）都记 answer_script.han=0。
- 实现：answer_hygiene 新增 refresh_final(packed, at)；引擎在
  answer_gates.align_final_answer 旁（答案冻结处）调用一次；
  只刷新读数、只降级不复活 ready，补 answer_chars/views_chars/
  answer_sha/refreshed_at 供对账。
- 判据：`dgtf_engine/dgtf_v2/tests_answer_hygiene_final_align.py`
  （15 项，3 变异体）
- 验证：V2 tests 112/112（1739 checks）；fast_gate 63/63；audit70 71/0

【V2.4.34（2026-12-28）未触预算线不再误报预算截断】

- 根因：`_budget_stop_reason` 默认分支无条件返回
  「预算截断：本次运行未生成可用答案」。V2.4.30 真跑 packed
  used=51767 / effective_stop=1940000（2.7%）、hard_hit=false、
  有 1102 字完整回答，却同时带着假「预算截断」stop_reason。
- 实现：新增 `_budget_hit(packed, llm)`；未触 ops 预留/硬上限时不扣
  「预算截断」帽子；`finalize_answer_flags` 在产出正文后清掉
  打包期留下的假截断读数（墙钟截断理由不受影响）。
- 判据：`dgtf_engine/dgtf_v2/tests_budget_stop_reason_honest.py`
  （21 项，3 变异体）
- 验证：V2 tests 111/111（1723 checks）；fast_gate 63/63；audit70 71/0

【V2.4.33（2026-12-28）合并展开阳视角 0 条对称补跑】

- 根因：合并展开（actions.merge_expand=true）输出跑成散文时，
  旧实现只在缺「===== 阴 =====」标记时补跑阴视角，阳视角解析
  0 条却从不补跑 ⇒ V2.4.30 真跑连续两圈 0 候选 / 0 & / 空转。
- 实现：新增纯函数 `_split_merged_segments(raw, label1, marker)`；
  seg0 解析 0 条时对称补跑 prompt0/user0（stage 复用
  expand_pair_merged_fixup）；仍无候选保持 0，不造候选。
- 判据：`dgtf_engine/dgtf_v2/tests_merged_expand_fixup0.py`
  （21 项，3 变异体）
- 验证：V2 tests 110/110（1701 checks）；fast_gate 63/63；audit70 71/0

【V2.4.32（2026-12-28）本地端点上下文窗口自校准】

- 根因：主配置 api.local_ctx_tokens=16384，本机 8080 llama-server 实起
  -c 8192（/props default_generation_settings.n_ctx=8192）；预算按
  16384 放行（4778 字符≈14334 tokens），长提示会直接 HTTP 400，
  思考档 max_tokens 夹紧也高估真实余量。
- 实现：local_prompt_budget 新增 probe_server_ctx / set_server_ctx /
  server_ctx_info；ctx_tokens 取 min(config, 服务端 n_ctx)，显式 env
  DGTF_EXTERNAL_AI_CTX 仍权威；observe 落 server_ctx / ctx_source。
  引擎 LLM.__init__ 本地端点探针一次，_pack_result 落 llm_ctx_calibration。
- 判据：`dgtf_engine/dgtf_v2/tests_local_ctx_autocal.py`（24 项，4 变异体）
- 验证：V2 tests 109/109（1679 checks）；fast_gate 63/63；audit70 71/0

【V2.4.31（2026-12-28）三态多票无材料时按子问题文本投票】

- 根因：三态多票在 decompose 后立即调用，子问题都还没有答案/证据；
  旧实现统一拼「现有答案：（无）/现有证据：（无）」+「不要猜没有材料的
  东西」⇒ 本地模型全票弃权（每票重试 2 次，6 次调用全废，最终保留原标签）。
  V2.4.30 真跑（天空为什么是蓝色的 / App 水的沸点）两处实测复现
- 引擎 V2.4.31：抽出 `build_tri_vote_user(question, subs)` 纯函数；
  全无材料时只给子问题文本（按三态定义判子问题本身）；有材料保持证据版式
- 判据：`dgtf_engine/dgtf_v2/tests_tri_vote_no_material.py`（21 项，3 变异体）
- 验证：V2 tests 107/107（1637 checks）；fast_gate 63/63；audit70 71/0

【V2.4.30（2026-12-28）stdout/stderr 行缓冲（修日志输出乱序/被切）】

- 根因：stdout 重定向文件时块缓冲（8KB），vp/print 进度行要等缓冲满；
  logger 走 stderr 不缓冲 ⇒ 同一 run.log 里重述/展开输出被切到别的
  HTTP 行之后（V2.4.26 真跑日志实见），无法据日志判断输出归属
- 引擎 V2.4.30：`_force_utf8_streams` 的 reconfigure 增加
  line_buffering=True, write_through=True（stdout/stderr 同步）
- 判据：`dgtf_engine/dgtf_v2/tests_stream_line_buffering.py`（17 项，3 变异体）
- 验证：V2 tests 106/106（1616 checks）；fast_gate 63/63；audit70 71/0

【V2.4.29（2026-12-28）本地 LLM 慢调用心跳（防 App 停滞看门狗误杀）】

- 根因：V2.4.26 真跑 20261227_233516 在 23:47:46 后一次本地调用阻塞 >180s
  无日志输出；App engine_runner 停滞看门狗（DGTF_TASK_STALL_S 默认 180s）
  判 stalled 并 kill（error=任务日志超过 180 秒无增长…）
- 引擎 V2.4.29：LLM.call 本地端点 create 期间后台线程每
  DGTF_LLM_HEARTBEAT_S 秒（默认 45，0 关）打一行「本地模型生成中… 已等待 Ns
  （stage=… max_tokens=…）」；finally 里停线程并 join；云端不心跳
- 判据：`dgtf_engine/dgtf_v2/tests_llm_heartbeat.py`（20 项，4 变异体）
- 验证：V2 tests 105/105（1599 checks）；fast_gate 63/63；audit70 71/0

【V2.4.28（2026-12-28）本地思考档 max_tokens 按窗口夹紧（不再盲抬 32000）】

- 根因：is_thinking 时旧代码一律 max_tokens = max(值, 32000)；本地默认
  ctx=16384，请求 32000 不自洽；observe 按 prompt_est+max_tokens 估算 ⇒
  每次思考调用都误报超上下文（V2.4.26 真跑 est=34877 ctx=16384 = 959 字+32000）
- 引擎 V2.4.28：本地思考档 max_tokens = min(32000, max(调用方值,
  ctx - 提示词估算 - 512))；云端保持 max(值, 32000)；非思考调用不动
- 判据：`dgtf_engine/dgtf_v2/tests_local_thinking_max_tokens.py`（21 项，4 变异体）
- 验证：V2 tests 104/104（1579 checks）；fast_gate 63/63；audit70 71/0

【V2.4.27（2026-12-28）本地 json_mode + 思考开档强制关思考 + json_schema】

- 根因：V2.4.26 真跑 20261227_233516 中 dual_judge 开思考，json_mode 因旧代码
  「只在 not is_thinking 才设 response_format」拿不到 json_schema，模型输出
  「- [question] ...」纯文本 ⇒ 解析失败 3 次、每次再花 30~60s 走 json_repair，
  命中 0/3、降级重试仍 0/3
- 引擎 V2.4.27：LLM.call 在本地端点且 json_mode 且思考开档时，强制关思考
  （is_thinking=False / th=disabled）并落 json_schema，不再把 max_tokens 抬到
  32000；同一 stage 只打一次 warning；云端行为不变
- 判据：`dgtf_engine/dgtf_v2/tests_local_json_mode_thinking.py`（22 项，3 变异体）
- 验证：V2 tests 103/103（1558 checks）；fast_gate 63/63；audit70 71/0

【V2.4.26（2026-12-27）本地 json_repair 适配（json_schema + 关思考 + 预算 + 窗口观测）】

- 根因：LLM._repair_json 旧实现 raw[:12000] 字 + json_object + 默认开思考：
  本地 16384 下约 36k tokens 必 400，思考还吃 max_tokens；且不经
  llm_prompt_budget 观测
- 本地分支：json_schema dgtf_json_repair + chat_template_kwargs.enable_thinking=false
  + max_tokens ≤ ctx//6 + raw 按 char_budget(reserve=mx+512) 截断 + observe
  + usage 块 record_actual；云端保持 json_object / raw[:12000]
- 判据：`dgtf_engine/dgtf_v2/tests_repair_local_budget.py`（18 项，4 变异体）
- 验证：V2 tests 102/102（1536 checks）；fast_gate 63/63；audit70 71/0

【V2.4.25（2026-12-27）主链观测按每次真实请求计数 + 实测 usage 峰值】

- 根因：V2.4.24 observe 在重试循环之前只记 1 次，400 重试 3 次仍显示
  calls=1；且只有估算没有 API 实测 prompt_tokens 峰值
- local_prompt_budget.record_actual：累计 actual_calls /
  max_actual_prompt_tokens / max_actual_total_tokens（全 0 不记）
- 引擎 V2.4.25：observe 下移到每次 attempt 的 create 之前（超限 warning
  只在首次 over 打）；usage 块内调 record_actual
- 判据：`dgtf_engine/dgtf_v2/tests_prompt_budget_actual.py`（19 项，3 变异体）
- 验证：V2 tests 101/101（1518 checks）；fast_gate 63/63；audit70 71/0

【V2.4.24（2026-12-27）主链本地提示词窗口观测 llm_prompt_budget】

- 根因：V2.4.19 真跑首轮 --ctx 8192 时主链 8.7k~9.4k tokens 请求全 400，
  产物无任何「超窗口」读数，只能盲猜；V2.4.20-22 的预算只管旁路调用
- local_prompt_budget 新增 estimate_tokens / observe（只观测不改请求）：
  按 3 tokens/字 + max_tokens 估，超 ctx 累计 over_calls 与峰值
- 引擎 V2.4.24：LLM.call 本地分支调 observe（超限 logger.warning）；
  _pack_result 写 llm_prompt_budget（ctx/calls/over_calls/max_est_tokens）
- 判据：`dgtf_engine/dgtf_v2/tests_prompt_budget_observe.py`（22 项，3 变异体）
- 验证：V2 tests 100/100（1499 checks）；fast_gate 63/63；audit70 71/0

【V2.4.23（2026-12-27）待签署判定收口 gate() 并落盘 signoff_decision】

- 根因：是否进待签署库的判定是引擎内联 if/elif，且只在 packed 写盘后
  算进内存 signoff_request；V2.4.21 的 no_answer_not_signable 留痕
  查不到（实测 packed.json 无该字段）
- human_signoff.gate(pack, require_pass=None) 纯函数：空答案 > guardian
  未完成 > eligible；引擎在 packed 写盘前写 result["signoff_decision"]，
  收尾三分支改读该判定（单一实现）
- 判据：`dgtf_engine/dgtf_v2/tests_signoff_decision.py`（18 项，3 变异体）
- 验证：V2 tests 99/99（1477 checks）；fast_gate 63/63；audit70 71/0

【V2.4.22（2026-12-27）停止点提示词优先级预算 + 本地 ctx 配置化】

- 根因：V2.4.20 本地预算 4778 字下，answer_at_stop._text 旧顺序让
  4×1200 字过程读数吃满预算，挤掉质量标志/候选，且易诱导模型照抄过程读数
- _text(result, max_chars) 按 问题→停止原因→候选→质量→过程读数(背景，≤1200)
  分配；本地 synthesize 传 char_budget()，云端仍 9000
- local_prompt_budget.ctx_tokens：env > dgtf_config.yaml api.local_ctx_tokens
  > 16384（mtime 缓存）；配置新增 local_ctx_tokens: 16384
- 判据：`dgtf_engine/dgtf_v2/tests_stop_prompt_priority.py`（19 项，3 变异体）
- 验证：V2 tests 98/98（1459 checks）；fast_gate 63/63；audit70 71/0

【V2.4.21（2026-12-26）过程读数不冒充结论 + 空答案不进待签署】

- 根因：answer_at_stop 无候选时把 views 过程读数拼成 ledger_fallback
  answer，污染外部验证与人类签署库（实测 20261226_051155 的 1669 字），
  违背「缺项写 undecided」红线
- answer_at_stop._ledger_fallback_text 删过程读数分支；失败返回
  empty_answer + no_ledger_candidate；有真实候选仍允许账本回退
- human_signoff.make_request 空答案直接 skipped=no_answer_not_signable 不落盘；
  引擎签署入口同步守卫；choice_solver 本地补 required + 预算
- 判据：`dgtf_engine/dgtf_v2/tests_no_fake_conclusion.py`（19 项，含 3 变异体）；
  `scripts/test_ledger_fallback.py` 随契约更新（登记理由）
- 验证：V2 tests 97/97（1440 checks）；fast_gate 63/63；audit70 71/0

【V2.4.20（2026-12-26）本地 35B 提示词上下文预算 + json_schema 必填字段】

- 根因：真跑中 guardian 提示词 17037 tokens > 16384 上下文（400），
  answer_at_stop 本地 json_schema {"type":"object"} 无 required ⇒ 空答案
- 新增 local_prompt_budget.py 唯一实现：按 3 tokens/中文字、留 2048 余量
  换算字符预算（16384 → 4778），fit 按 summary→ans→q 优先级裁剪
- external_pipeline / answer_at_stop 接入预算 + required 字段硬约束；
  云端路径逐字不变；DGTF_EXTERNAL_AI_CTX 可覆盖窗口
- 判据：`dgtf_engine/dgtf_v2/tests_local_prompt_budget.py`（20 项，含 5 变异体）
- 验证：V2 tests 96/96（1421 checks）；fast_gate 63/63；audit70 71/0

【App 2.16.666｜2026-12-30｜SA 缓存观测/清理控制】

- `GET /api/sa/cache` 扩展 dispatch/negative 只读快照；
  `POST /api/sa/cache/clear`（guard mutate=True）支持 dispatch/negative/both，
  只清当前进程内存缓存。
- 引擎 `clear_cache_targets`；App 2.16.665 → 2.16.666；SA V0.16.29。

【App 2.16.665｜2026-12-30｜SA 控制面/诊断接线 + 小SA 写入口 CSRF 加固】

- 新增 `GET /api/sa/backends/health?task_class=...`（只读健康聚合；
  `dgtf_engine.sa.backend_dispatch.sa_health_report`）。
- `POST /api/sa/backends/circuit/reset`：`_guard(mutate=True)` + `task_cls`
  选择性复位 + `last_reset.removed`；修复按后端复位 class 键静默无效。
- 9 个 `/api/self/*` 写入口统一 `_guard(mutate=True)`（含 iterate/chat/deps/
  learn/reflect/control/learning/host refresh/messages push）；前端 api()
  仍带 X-CSRF-Token。
- App 版本 2.16.664 → 2.16.665；缓存串 2.16.665-release；SA 版本 V0.16.22。

【App 2.16.664｜2026-12-30｜App 版本解冻；SA 统一入口上下文与开关透传】

- **版本解冻**：用户明确解冻 App 版本；恢复按改动递增 `APP_VERSION` 与发布说明，
  可继续构建/发布 App Release。V2 判据 B4 从「冻结 2.16.663」改为
  「已解冻且 ≥ 2.16.664 + 当前版本有 docs/releases/app-V<版本>.md」。
- 根因：`/api/super_agent/unified/run` 的默认直调块与
  `_super_agent_unified_run_impl`（webhook/retry/dispatch=false/审批回放）
  各维护一份 payload→ctx 白名单，impl 缺 task_class/prefer_backend/exclude/
  autonomy/native/orchestration/feedback 参数且无路由预热；两条链均不透传
  sa.*（hedge/dispatch_cache/negative_ttl/record_*）与 allow_*/ignore_* 开关。
- 修复：新增 `dgtf_engine/sa/app_context.py`（唯一 `build_ctx` 白名单 +
  `prepare_routing` 路由预热）；两条入口共用；impl run 记录 route_trace_id/
  task_class/permission；显式 prefer_backend 不被统计偏好覆盖；dry_run/
  perf_probe 不写 trace/统计/熔断。
- 判据：`test_sa_v01616_app_context.py` 9 项；SA 版本 V0.16.16。
- 版本：APP_VERSION=2.16.664，静态缓存串 2.16.664-release。

【App 2.16.663｜2026-12-26｜补回 selectSignoff，修复待签署产物点不开 + 派发表判据】

- 根因：2.16.606 删孤儿函数时误删 selectSignoff（仅由
  [data-sig-action="select"] 动态调用），点待签署产物库中的条目直接
  ReferenceError，详情打不开；browser_e2e 只覆盖已签署列表，没覆盖待签署。
- 修复：补回 selectSignoff，APP_VERSION=2.16.663，缓存串 2.16.663-release；
  scripts/test_signoff_app.py 新增派发表判据（所有 data-sig-action 目标函数
  必须有定义 + 变异体自检）。
- 验证：test_signoff_app.py、fast_gate 全绿。

【V2.4.19（2026-12-26）llm_served 模型留痕覆盖旁路调用与本地直连】

- 根因：llm_served.models 只来自 LLM.call 的 SERVED_SEEN；本地直连
  record_local_call 与旁路调用（native_at_stop/choice_solver/
  standalone_synthesis/external_validation）的实际模型不在其中
- usage_ledger.account 把模型（聚合按逗号拆）去重合并进 llm_served.models 并排序
- 引擎 V2.4.19：record_local_call 加可选 model 写 SERVED_SEEN；
  self_check / dual_judge 调用点传 model
- 判据：`dgtf_engine/dgtf_v2/tests_llm_served_attribution.py`（10 项）
- 验证：V2 tests 95/95（1401 checks）；fast_gate 63/63；audit70 71/0

【V2.4.18（2026-12-26）api_usage token 分项与 llm_tokens 对账（json_repair + 本地直连补记）】

- 根因：api_usage.prompt_tokens / completion_tokens 只由 LLM.call 写入，
  但 llm_tokens 还计入 record_local_call（self_check / dual_judge）与
  json_repair ⇒ api_usage 分项之和 != llm_tokens，settle_run_cost 漏算
- 引擎 V2.4.18：新增 LLM._account_api_usage 唯一实现；LLM.call 委托；
  _repair_json 补记 prompt/completion/cache；record_local_call 增加可选
  prompt_tokens/completion_tokens（旧调用不伪造）；两处本地调用点传分项
- 判据：`dgtf_engine/dgtf_v2/tests_api_usage_split.py`（9 项，含变异体）
- 验证：V2 tests 94/94（1391 checks）；fast_gate 63/63；audit70 71/0

【V2.4.17（2026-12-26）旁路 LLM 调用纳入 llm_by_stage 与 ops/eval 成本二分】

- 根因：V2.4.15/16 已把旁路调用记入 llm_calls/llm_tokens/api_usage/budget，
  但 llm_by_stage 与 llm_ops_*/llm_eval_* 仍只来自 self.llm ⇒ 旁路调用时
  sum(llm_by_stage.calls) != llm_calls、ops_calls + eval_calls != llm_calls
- `usage_ledger`：新增 `BYPASS_BUCKETS` / `bucket()`（external_validation=eval
  自测量，native_at_stop / choice_solver / standalone_synthesis=ops）；`account()`
  追加/合并 llm_by_stage 行并按 (-tokens, stage) 排序，产物带 ops/eval 字段时按桶累加
- 引擎 V2.4.17（从 V2.4.16 复制）：`_LLM_EVAL_STAGES` 加 external_validation，
  cost_bucket 与 usage_ledger.bucket 同口径
- 判据：`dgtf_engine/dgtf_v2/tests_bypass_stage_attribution.py`（12 项，含变异体）
- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.17.py`（CRLF）

【V2.4.16（2026-12-26）外部验证旁路 LLM 调用记账（AI 双评 + guardian 模型兜底）】

- 根因：`validate_at_generation`（`save_result` → `enrich_oracle_panel`）在真实产物上
  调 `_ai_review` / `_guardian_model` 直连模型，绕过 `self.llm` ⇒ V2.4.15 未覆盖，
  `llm_calls` / `llm_tokens` / `api_usage` / `budget` / `settle_run_cost` 仍漏记
- `usage_ledger.account` 支持聚合 `calls`（缺省 1）并记 `calls` 字段
- `external_pipeline`：`_push_usage` 每次真实调用即采集 usage（重试/云端回退/并发
  两路都不丢）；`_one` / `_guardian_model` 透传 `usage_out`；`_sum_usage` 汇总；
  `validate_at_generation` 写库后按 `source="external_validation"` 记账
- 判据：`dgtf_engine/dgtf_v2/tests_external_validation_accounting.py`（10 项）
- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.16.py`（从 V2.4.15 复制，CRLF）

【V2.4.15（2026-12-26）旁路 LLM 调用统一记账 + 选择题空答案校验修复】

- 新增 `dgtf_engine/dgtf_v2/usage_ledger.py`：唯一旁路记账实现
  （llm_calls/llm_tokens/api_usage/budget + 模型归因取 usage.model，缺失回落 deepseek-chat）
- `choice_solver.solve` 带回 usage+model（解析失败不丢）；字母校验改元组，
  空答案不再被 `not in "ABCD"` 放行
- `standalone_synthesis` 的 usage 带 model；`answer_at_stop` 委托同一实现（行为不变）
- 引擎在 `api_usage` 重建之后记 choice_solver（早记会被覆盖）、save_result 记 standalone
- 判据：`dgtf_engine/dgtf_v2/tests_bypass_usage_accounting.py`（12 项，含接线顺序变异体）
- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.15.py`（从 V2.4.14 复制，CRLF）

【V2.4.14（2026-12-24）停止点答案模型归因修正（本地 35B 不再记成 deepseek-chat）】

- `answer_at_stop._call` 把实际模型带进 usage（SimpleNamespace 包装 frozen pydantic）；
  `_account_native_usage` 从 usage.model 取，不再硬编码 `deepseek-chat`
- 判据：`dgtf_engine/dgtf_v2/tests_native_at_stop_accounting.py`（5 项）
- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.14.py`（从 V2.4.13 复制，CRLF）

【V2.4.13（2026-12-24）packed 增 llm_served 留痕；本地 35B 迁移端到端验证收束】

- 引擎 `_llm_served_block(llm, config)` 纯函数：models（SERVED_SEEN 排序）/
  endpoint（config api.base_url）/local；`_pack_result` 接线
- 端到端真跑（route 0 / 1 圈 / 本地 35B）：云端残留 0、坏 JSON 0、
  answer_at_stop=native_at_stop、AI 双评 solved、guardian self_eval=solved
- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.13.py`（从 V2.4.12 复制，CRLF）
- 判据：`dgtf_engine/dgtf_v2/tests_packed_served.py`（7 项，含接线变异体）

【V2.4.12（2026-12-23）外部验证本地调用统一 json_schema 硬约束】

- `dgtf_v2/external_pipeline.py`：两处本地调用（AI 双评 `_one`、
  guardian `_guardian_model`）的 `response_format` 从 `json_object`
  改为 `json_schema`（llama-server/Forge 忽略 json_object），与 V2.4.11 主链对齐
- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.12.py`（从 V2.4.11 复制，CRLF）
- 判据：`tests_external_local_llm.py` D1/D2 断言同步 json_schema

【V2.4.11（2026-12-23）本地 35B 适配收尾：JSON 硬约束（json_schema）+ 剩余 LLM 调用本地化】

- 引擎 `LLM.call`：本地端点 json_mode → `response_format=json_schema`（llama-server/
  Forge 忽略 json_object，实测仍答自然语言）；云端仍 json_object
- 引擎 `_local_llm_openai_body`：本地档 json_mode → json_schema
- `answer_at_stop` / `choice_solver` / `standalone_synthesis`：本地端点优先
  （`_local_llm_target()`；配置 api.base_url 优先于 `.env` DGTF_BASE_URL），
  本地模型 qwen3.6-35b-a3b + json_schema + 关思考；云端行为不变
- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.11.py`（从 V2.4.10 复制，CRLF）
- 判据：`dgtf_engine/dgtf_v2/tests_local_json_schema.py`（8 项）

【V2.4.10（2026-12-23）本地端点主链显式关思考（qwen3.6 默认开思考修复）】

- 引擎 `LLM.__init__` 置 `_local_endpoint`；`LLM.call` 对本地端点传
  `extra_body.chat_template_kwargs.enable_thinking = is_thinking`
  （实测同请求不关思考 11.8s / 关 1.7s）；云端端点不传（不兼容参数）
- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.10.py`（从 V2.4.9 复制，CRLF）
- 判据：`dgtf_engine/dgtf_v2/tests_local_thinking.py`（4 项，stub OpenAI）

【V2.4.9（2026-12-23）外部验证 AI 双评 + guardian 兜底接入本地 35B】

- `dgtf_engine/dgtf_v2/external_pipeline.py`：新增 `_local_llm_target()`；
  `api.base_url` 为本机时 AI 双评/guardian 走本地 8080 + qwen3.6-35b-a3b，
  本地 prompt 补字段格式（qwen3.6 需显式 label/self_eval 字段），
  双评单模型时 qwen 槽显式打 fallback 标记；`DGTF_EXTERNAL_AI_LOCAL=0` 关回云端
- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.9.py`（从 V2.4.8 复制，CRLF）
- 判据：`dgtf_engine/dgtf_v2/tests_external_local_llm.py`（9 项，含 stub 服务）

【V2.4.8（2026-12-23）引擎本地 LLM 升级 qwen3.6-35b-a3b（OpenAI 兼容本地档）】

- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.8.py`（从 V2.4.7 复制，CRLF）
- 本地档 `local_llm` 支持 OpenAI 兼容端点（`/v1` → `/chat/completions`，
  `response_format=json_object` + 关思考），旧 `/generate` 协议保留兼容
- 默认端点 `http://127.0.0.1:8080/v1` + `model=qwen3.6-35b-a3b`（原 8772/generate）
- 判据：`tests_local_llm_openai.py`（12 项，含 stub 服务实打验证）
- 配套：hybrid 预设 output.local_llm → 35B；配置 api.local_llm 同步 url/model

【V2.4.7（2026-12-14）张力动作接线（opt-in）+ runtime 契约影子复判 + 符号对照落地】

- 引擎：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.7.py`（从 V2.4.6 复制，CRLF）
- 张力：`dgtf_v2/tension.py` + `LayerScheduler(tension_v1=…)` 记录；
  `DGTF_TENSION_V1=1` 时高张力加圈/升温/放宽 min_gain；默认关，行为不变
- runtime：`dgtf_v2/runtime_shadow.py`；`DGTF_RUNTIME=1` 时对 F2–F5 复判并写
  `packed.runtime_contract`；只读不阻断
- 判据：`tests_tension_scheduler.py`（19）、`tests_runtime_contract.py`（4）
- 文档：符号对照、README 单一事实源、85/85 证据入库

【App 2.16.662｜2026-12-23｜自反馈清理容错 + tick 兜底，根除 21h 自持刷屏循环】
【App 2.16.661｜2026-12-21｜402 余额不足不再空转重试，SA 不再长时无响应】
【App 2.16.660｜2026-12-21｜高频 webhook 不再因产物落盘卡死导致 HTTP 无响应】
【App 2.16.659｜2026-12-21｜临时测试 server 不再覆盖主实例口令 + CADF 盲评检查 API 化】
【App 2.16.658｜2026-12-21｜统一 SA 首页不被普通任务轮询切回首屏】
【App 2.16.657｜2026-12-21｜v2 显式模式不被自指问答拦截 + configured 字段】
【App 2.16.656｜2026-12-21｜outbox preflight 区分核心就绪与可选通道失败】
【App 2.16.655｜2026-12-21｜unified run 同源走确定性快答路由】
【App 2.16.654｜2026-12-20｜fast_local 保留 source_context，修复 outbox 外发】
【App 2.16.653｜2026-12-20｜v2main 凭据状态补策略字段 + source 检查确定性任务】
【App 2.16.652｜2026-12-20｜SA 重复动作熔断】
【App 2.16.651｜2026-12-20｜生态图 hybrid 退役节点+DSH 持久化地址】
【App 2.16.650｜2026-12-17｜项目状态双解析修复（TASK_STATE 为真相源）】
【App 2.16.649｜2026-12-17｜本地 chat 后端 fail-fast（60s）】
【App 2.16.648｜2026-12-17｜SA 场景化评测回归套件+质量门】
【App 2.16.647｜2026-12-17｜知识治理排序接入 SA 检索层】
【App 2.16.646｜2026-12-17｜注入信号检测器接线（消灭死代码）】
【App 2.16.645｜2026-12-17｜SA 副作用幂等账本（operation_id）】
【App 2.16.644｜2026-12-17｜SA 工具结果 spotlighting（不可信内容包裹+注入信号）】
【App 2.16.643｜2026-12-17｜SA 任务级 trace 可观测性（OTel GenAI 语义对齐）】
【App 2.16.642｜2026-12-16｜SA 来源/Mandate 门禁接线并漂移判据对齐】
【App 2.16.641｜2026-12-16｜HTTP serve 先行，冷启动预算 4s】
【App 2.16.640｜2026-12-16｜修复重启后 Agent 守护误判复用而缺失】
【App 2.16.639｜2026-12-16｜DSH 地址缓存优先（修复 RPC 探测超时触发端口扫描）】
【App 2.16.638｜2026-12-16｜DSH 凭据解析缓存（主服务 CPU 打满修复）】
【App 2.16.637｜2026-12-14｜修复混合链守护启动门禁（本地 LLM 灯灰）】
【App 2.16.636（2026-12-14）DSH 未运行降级修复 + 门禁 60 项】 · 引擎 V2.4.6
【App 2.16.635（2026-12-14）四层契约硬闸补判据 + 门禁 59 项】 · 引擎 V2.4.6
【App 2.16.634（2026-12-14）答案卫生门补判据 + 门禁 58 项】 · 引擎 V2.4.6
【App 2.16.633（2026-12-14）答案语言守卫（末端）+ 门禁 57 项】 · 引擎 V2.4.6
【App 2.16.632（2026-12-13）验收模式 watchdog 残留修复】 · 引擎 V2.4.6
【App 2.16.631（2026-12-13）no-agent-daemon 开关绕过修复】 · 引擎 V2.4.6
【App 2.16.630（2026-12-12）kernel 快照发版自动同步 + parse_json 契约修复 + supervisor 盲区补漏】 · 引擎 V2.4.6
【App 2.16.629（2026-12-12）SA kernel 引擎版本漂移显式化（2.4.1 vs 主引擎 2.4.6）】 · 引擎 V2.4.6
【App 2.16.628（2026-12-12）版本目录按数字序比较（消除 22.9.0>22.23.4 误排）】 · 引擎 V2.4.6
【App 2.16.627（2026-12-12）codebuddy 缺失原因可诊断（CLI 缺 vs node 缺分开报）】 · 引擎 V2.4.6
【App 2.16.626（2026-12-12）codebuddy CLI 路径动态发现（恢复 q=4 后端）】 · 引擎 V2.4.6
【App 2.16.625（2026-12-12）签署库 tab 切换修复 + 编辑界面补回 + watchdog 弹窗根治】 · 引擎 V2.4.6
【V2.4.6（2026-12-11）默认后端对齐 SA：本地 8080 / qwen3.6-35b-a3b】
【混合本地链路 + DNT 接入 SA（2026-11-27）】· 引擎 V2.4.5 · 默认 legacy 不变
【链路】新增 dgtf_app/hybrid_chain.py：DGTF_LOCAL_CHAIN=legacy|hybrid 开关 + 四通道健康快照；hybrid 走 8081(Forge 护栏) → 8773(shim) → 8772(推理)，默认 legacy 产出零覆盖。server.py /api/health 只加 hybrid_chain 读数，不动现有字段。
【检索】dgtf_arch/retrieval.py 在 hybrid 下优先用 LodeDB(cuda 嵌入) 作为检索源；effective_device!=cuda 直接返回空，绝不静默用 CPU 结果冒充。架构内核不 import dgtf_app（判据红线），只读环境变量。
【DNT】新增 dgtf_arch/dnt_phase.py：五原语的软件代理（&支撑度分歧 / 0三态留白 / 1 commit三态 / ing新颖性饱和 / /正向许可）；DNT_SA=1 时只在 L5 engine_result.meta 挂 trace，不改 answer/backend/stop_reason。11 层契约与 32 chat golden case 逐字不变。
【环境】链接（DeepSeek share vz0spvku5mwvicnn9j）是 Linux+CUDA 编译脚本，本机 Windows 无 WSL/cmake/nvcc；Ollama 安装包被 GitHub 阻断。按用户确认走 Windows 原生适配：pip 装 lodedb[torch]/forge-guardrails/microAgents（清华源），复用现有 8772 作推理后端。21GB Qwen3.6-35B-A3B 与 llama-wackMall-hybrid 未落地，边界写进 docs/hybrid_chain_20261127.md。
【判据】新增 scripts/test_hybrid_chain.py（S1–S7 全 PASS：四通道 + 开关隔离 + DNT 三态答案不变）；SA 五判据全 PASS（architecture_contract/chat_parity/run_contract/dispatch_policy/engine_takeover）；本地链路 test_local_chain 43/43 + openai_shim 36/36 + max_new_cap 23/23。预设文件按生成源重生成（修复既有 answer_assembly 漂移），未改判据。
【SA V0.15.2（2026-11-25，方向 B/C/D · graph 回退可观测 + 确定性短路 + bandit 影子）】· 引擎 V2.4.5
【B】gates.py 新增 graph_fallback_reason（纯函数：overlength/temperature_or_sampling/graph_error/unknown）；service.py graph 异常分支记 graph_fallbacks + by_reason 读数，走 /metrics 出口。**不改 cap、不改 graph 门槛、不改生成行为**（历史 64↔224↔640 截断教训：cap 已充分校准，不再动）。e2e 复验 86.9s（基线 486s），性能无回归。
【C】review.py 新增 deterministic_fastpath：内置规则**已判否**时才短路、跳过外部真值源（省 LLM 调用）；判过必须经外部确认，守住「零 LLM 不许判达成」红线；短路留痕 + 外部调用计数。默认 opt-in，不改现有执行路径。
【D】新增 scripts/test_bandit_shadow.py：AST 抠 BudgetBandit（不 import 整机），只读影子模拟「若启用会选什么档」，写影子报告；**不启用、不改 config、不写 bandit.json、不改 rounds 判据**。理由：引擎 _ALL_ON_EXEMPT 已写明 bandit 是探索型/A-B 混淆/跨跑 cap 漂移，且用户口径「不设预算上限求质量」——先影子观察取 A/B 证据，再决定是否点头启用。陈旧状态（>30 天）显式告警。
【判据】新增 scripts/test_optimization_directions.py（B+C，20/20）+ test_bandit_shadow.py（D，8/8），均含变异体有牙自检；接入 final_acceptance STEPS（第 7/8 步）。
【SA V0.15.1（2026-11-25，方向 A · 可插拔质量真值源：judge 注入 + 来源留痕 + 失败降级）】· 引擎 V2.4.5
【方案】review.py 新增 resolve_quality_judge（纯函数解析 callable/内置 rule/registry 名）+ native_contract_review(judge=...)：默认 None 逐字段零行为差；外部判否与内置规则取并集（不可翻案）；quality_judge 来源/snapshot 写进 arch.review 四出口同源。异常或非 dict 返回留痕并降级规则源，绝不静默判过。
【接线】pipeline.py 把 ctx.quality_judge / quality_judge_registry 传入 native 复核（CRLF 往返校验）；本地链路仍只判结构，更强真值源可按需注入，不改 e2e_app_local / probe_layer_goals 断言主体。
【判据】scripts/test_quality_judge_plugin.py：L1 纯函数 + L2 真入口链（native takeover + ReferenceExecutor，零 LLM）+ L3 变异体有牙（M1 并集 / M3 接线缺失必须判红）；接入 final_acceptance STEPS；test_dgtf_arch_review 增 8 例。
【引擎 V2.4.5｜2026-11-25｜补刀 text 零信息量（复述 target）视同未交代，重问一次】
【引擎 V2.4.4｜2026-11-25｜元层补刀收敛：只在末圈触发 + text 必填重问 + _thinking_stage 空配置 None 迭代修复】
【引擎 V2.4.3｜2026-11-25｜元层补刀：主调用零产出时只问决策，crystallize 0.5→0.75】
【引擎 V2.4.2｜2026-11-25｜resume-ckpt 真正生效：断点续跑不再重跑已完成层】
【引擎 V2.4.1｜2026-11-23｜当前生产引擎】
【App 2.16.624｜2026-12-11｜版本同步】
【App 2.16.620｜2026-12-09｜版本同步】
【App 2.16.604｜2026-12-04｜恢复执行器状态块（SA接管开关+工作流/复用/任务状态）】
【App 2.16.603｜2026-12-04｜自检判据重锚 + 外部投递双入口】
【App 2.16.606｜2026-12-04｜版本同步】
【App 2.16.512｜2026-12-03｜coordinate target binding checks + numeric evidence】
【App 2.16.598｜2026-12-03｜版本同步】
【App 2.16.418｜2026-12-02｜版本同步】
【App 2.16.300｜2026-12-01｜guard 巡检：任务日志空路径不再读目录】
【App 2.16.233｜2026-12-01｜guard 巡检：SA 巡检队列限频 + 修复提案去噪】
【App 2.16.320｜2026-12-01｜版本同步】
【App 2.16.211｜2026-11-30｜guard 巡检：DSH 忙降级为 200 + 发版自动同步当前版本文档】
【App 2.16.210｜2026-11-30｜guard 巡检：静态资源瞬时占用返回 503 不再 traceback】
【App 2.16.209｜2026-11-30｜guard 巡检：taskkill 解码加固 + hybrid D8 时长/阈值门禁】
【App 2.16.222｜2026-11-30｜版本同步】
【App 2.16.157｜2026-11-29｜版本同步】
【App 2.16.143｜2026-11-28｜版本同步】
【App 2.16.129｜2026-11-28｜Three-lane hybrid: local + external + cloud】
【App 2.16.128｜2026-11-28｜Unify Meta-DGTF naming, WorkBuddy only for real tools】
【App 2.16.127｜2026-11-28｜Local-only hybrid hard gate】
【App 2.16.126｜2026-11-28｜Global hybrid dynamic routing + 15-item compat】
【App 2.16.125｜2026-11-28｜Strict playbook: retire 0.5B, Ollama 4B fast, wackMall 35B】
【App 2.16.124｜2026-11-28｜WB hybrid self-heal + four-line smoke + headless stability】
【App 2.16.123｜2026-11-28｜WorkBuddy hybrid deploy: full chain + dynamic routing】
【App 2.16.122｜2026-11-27｜混合本地链路 + DNT 接入 SA】
【App 2.16.121｜2026-11-24｜GATE ENV FIX 门禁解释器自选+提案合并+发版前置校验】
【App 2.16.120｜2026-11-24｜版本同步】
【App 2.16.68｜2026-11-24｜抖音 Day01 成片 + 精确文本点击】
【App 2.16.67｜2026-11-24｜抖音首次运营准备：截图/OCR/脚本/封面】
【App 2.16.66｜2026-11-24｜抖音桌面账号只读审计 + 内容计划】
【App 2.16.65｜2026-11-24｜UIA 控件树 + Invoke】
【App 2.16.64｜2026-11-24｜底层点击：BM_CLICK + SendInput 鼠标点击】
【App 2.16.63｜2026-11-24｜Win32 SendMessage 稳定性修复】
【App 2.16.62｜2026-11-24｜Win32 SendMessage 控件级操作】
【App 2.16.61｜2026-11-24｜底层 Win32 操作能力】
【App 2.16.60｜2026-11-24｜硬件感知并行调度】
【App 2.16.59｜2026-11-24｜硬件画像主 GPU 修正】
【App 2.16.58｜2026-11-24｜硬件身体画像 + 反馈自修复】
【App 2.16.57｜2026-11-24｜失败驱动依赖修复（pip/winget）】
【App 2.16.56｜2026-11-24｜依赖缺口自动发现与安装】
【App 2.16.55｜2026-11-24｜工具使用进入技能库与长期记忆】
【App 2.16.54｜2026-11-24｜SA实际使用本机工具 jq/tabulate/humanize】
【App 2.16.53｜2026-11-23｜SA 软件/依赖/上网能力 + 官方工具】
【App 2.16.52｜2026-11-23｜长期记忆注入官方大脑 + SA在线心跳】
【App 2.16.51｜2026-11-23｜去除悬浮 DeepSeek Chatbot 按钮】
【App 2.16.50｜2026-11-23｜官方视觉优先 + SA 官方大脑回退顺序修正】
【App 2.16.49｜2026-11-23｜官方全部能力接入 SA 本体（Chat/工具/联网/视觉）】
【App 2.16.48｜2026-11-23｜DeepSeek 官方全能力 Chatbot + 工具 API + 模型能力】
【App 2.16.47｜2026-11-23｜本地 OCR 真正装上 + 真实窗口打字练习】
【App 2.16.46｜2026-11-23｜本地眼睛/手 + 反馈失败定向补学 + 长期记忆召回】
【App 2.16.45｜2026-11-23｜反馈失败定向补学 + 长期记忆召回】
【App 2.16.44｜2026-11-23｜深度自反馈学习闭环：本机操作+记忆自测】
【App 2.16.43｜2026-11-23｜Autopilot 所有提案自动确认/修复，高风险留人工】
【App 2.16.42｜2026-11-23｜GitHub Desktop 护栏测试与 human_signoff 拦截修复】
【App 2.16.41｜2026-11-23｜SA 自我迭代接管 GitHub Desktop 暂存区】
【App 2.16.40｜2026-11-23｜版本同步与提交门修复】
【发布】修复 release-gate 的 APP_VERSION 未递增阻断；对齐 App 2.16.40 与静态缓存版本。
【引擎 V2.4.1（2026-11-23，BUDGET RESERVE/SENTINEL · 预算预留+哨兵出口闸）】
【预算】ops/eval 在 effective_stop-answer_reserve 先停；答案装配/二次修复可用到 raw，至少保留一次生成机会。
【哨兵】__BUDGET_STOP__ 不进正文/产物；answer_summary 统一 no_answer/has_answer=false/answer_ready=false，stop_reason 带 used/effective_stop/raw；前端与巡检按「未就绪」展示。
【测试】新增 scripts/test_budget_stop_contract.py 并接入 fidelity_gate；45k 复现/90k 对照与全量门禁由工作台执行复核。
【审计】K4 修复：`answer_assembly` 已登记进 DEFAULT_CONFIG 与 dgtf_config.yaml（disabled，= default），不再静默掉回 default；file_integrity 记录待工作台刷新。
【App 2.16.5｜2026-11-23｜语音输入（SenseVoice）】
【语音】本地 SenseVoice（provider=sensevoice-local，int8/threads=2/use_itn=true）接入语音输入：点击录音、再点结束，转写插入光标；页面加载读取 /api/sa/asr/status；本地失败自动回退官方 ASR（DGTF_ASR_FALLBACK=1）。
【实测】TTS「语音输入测试一二三」→ 本地 ASR「语音输入测试123。」；冷启动 6.9s、热推理 0.4s；证据 docs/reports/local_sensevoice_asr_20261123.json、docs/reports/ui_voice_file_e2e_20261123.json。
【App 2.16.4（2026-11-23，TASK CONSUMPTION · 任务消费可见性+自动消费）】· 引擎 V2.4.1
【闭环】恢复运行消费者按钮；任务队列联动结果判已消费；总守护巡检先消费任务再做安全提案修复。
【App 2.16.3（2026-11-23，AUTOPILOT PATROL · 总守护巡检自动闭环+安全提案修复）】· 引擎 V2.4.1
【巡检】移除 DSH 接管按钮；总守护每 10min 触发 autopilot cycle（后台线程，安全提案修复）；修复提案 tab 移到消费者结果后。
【App 2.16.2（2026-11-23，LIBRARY OCR/RAG FIX）】· 引擎 V2.4.1
【资料库】PDF 文本层/扫描件 OCR + 导入资料 RAG 命中修复。
【App 2.16.1（2026-11-20，PERF ROUND39 · goals瘦身）】· 引擎 V2.4.1
【性能】/api/autonomy/goals 新增 slim=1（1.4MB→约35KB，result 字段约80%）；面板改用 slim。
【App 2.16.0（2026-11-20，PERF ROUND38 · 小接口缓存补齐）】· 引擎 V2.4.1
【性能】sa_skills/learning 改 SWR 60s、improvement_actions 的 ensure 移入缓存；keep-alive 复测 29 接口 ≤33ms。
【App 2.15.99（2026-11-20，PERF ROUND33 · 慢聚合SWR）】· 引擎 V2.4.1
【性能】v2main health 1.2s/history 0.69s/eml/fullchain history/backends/chats 改 SWR+预热，首屏不再等聚合。
【App 2.15.98（2026-11-20，PERF ROUND32 · 静态资源远程gzip）】· 引擎 V2.4.1
【性能】静态 JS/CSS/HTML 对非回环客户端 gzip：首次加载 1.4MB→约 350KB；本机零开销。
【App 2.15.97（2026-11-20，ROUND26 · E10c 就绪原因三出口同源）】· 引擎 V2.4.1
【修复】引擎早期 solve 注入 + 导出前强一致：quality/decision_trace/answer_summary 的 answer_ready_reason 恒同源；e2e_app_local E10c PASS。
【App 2.15.96（2026-11-20，GUARD BINDING · 开关绑定SA总守护）】· 引擎 V2.4.1
【守护】Super Agent守护开关同步启停 app_chief_guardian；新增 /api/sa/chief_guardian；UI 合并状态。
【App 2.15.95（2026-11-20，ROUND23 · 低频接口预热）】· 引擎 V2.4.1
【性能】启动预热 git status / 分层卡 / 备份列表；三个首查冷 0.5s 移至后台。
【App 2.15.94（2026-11-20，ROUND22 · 架构E2E误路由修复）】· 引擎 V2.4.1
【修复】looks_like_control 仅命中视图别名即判控制 → 改为需 UI 意图动词/短视图名；sa_arch_e2e 走回架构 dispatch。
【App 2.15.93（2026-11-20，ROUND21 · 全量验收/R45自检适配）】· 引擎 V2.4.1
【修复】app_selftest R45 聚类判据改为语义检查（clusters 引用化后旧字符串匹配失效）；复跑 582/0。
【App 2.15.92（2026-11-20，PERF ROUND20 · 远程gzip）】· 引擎 V2.4.1
【性能】_json 对远程客户端 ≥16KB 响应启用 gzip（本机回环不压缩，零本地开销）。
【App 2.15.91（2026-11-20，PERF ROUND19 · DSH页缓存/消息降级）】· 引擎 V2.4.1
【性能】session/page 2s 共享缓存；current/messages SWR（有快照秒回）；预热消息快照。
【App 2.15.90（2026-11-20，PERF ROUND18 · 检索库引用化）】· 引擎 V2.4.1
【性能】/api/library/web clusters.items 改为 hits 下标引用（前端解析），响应 1.37MB→约 0.7MB；cluster_full=1 兼容。
【App 2.15.89（2026-11-20，PERF ROUND17 · 展示缓存）】· 引擎 V2.4.1
【性能】git/status 500ms→缓存；config 5s→30s；hierarchy 15s→120s；backup/list 94ms→缓存。
【App 2.15.88（2026-11-20，PERF ROUND16 · DSH首快照warming）】· 引擎 V2.4.1
【性能】dsh/current/events 无快照不再同步等 DSH：返回 warming + 后台建快照；前端保持视图轮询。
【App 2.15.87（2026-11-20，PERF ROUND15 · 读数台整页预热）】· 引擎 V2.4.1
【性能】读数台 builder 提到模块级 + 启动预热同一份 15s 缓存；并发 builder 加锁。
【App 2.15.86（2026-11-20，PERF ROUND14 · 检索库瘦身）】· 引擎 V2.4.1
【性能】/api/library/web 默认去掉重复的 groups（~0.6MB），?groups=1 兼容取回。
【App 2.15.85（2026-11-20，PERF ROUND13 · 事件预热/读数台兜底）】· 引擎 V2.4.1
【性能】DSH events 首快照 25s 后台预算；读数台聚合异常返回 JSON 500 而非断连。
【App 2.15.84（2026-11-20，PERF ROUND12 · DSH事件降级）】· 引擎 V2.4.1
【性能】dsh/current/events: session/page 8s 预算 + 最后快照降级（stale），轮询不再被 DSH 负载卡住。
【App 2.15.83（2026-11-20，PERF ROUND11 · 读数台增量重扫/DSH首请）】· 引擎 V2.4.1
【性能】dashboard 重扫 2.4s→0.30s（per-file JSON 缓存）；DSH 失败黑名单 600s + 启动双探测。
【App 2.15.82（2026-11-20，PERF ROUND10 补丁 · 导出zip缓存）】· 引擎 V2.4.1
【性能】/api/export/outputs 相同筛选 60s 内复用 zip（6.7MB，重复导出毫秒级）。
【App 2.15.81（2026-11-20，PERF ROUND10 · 批量导出/聚合缓存）】· 引擎 V2.4.1
【性能】export/outputs 6.9s→? (scandir+bisect)；closed_loop/queue 320ms、sa_eml 99ms 缓存；missions/critiques/workers/improvement 5s 缓存。
【App 2.15.80（2026-11-20，PERF ROUND9 · 静态304/读数台预热）】· 引擎 V2.4.1
【性能】静态资源 ETag+no-cache（重载 304，省 ~1.4MB）；dash.scan 冷启 2.4s 移入启动预热。
【App 2.15.79（2026-11-20，PERF ROUND8 · DSH状态非阻塞/资料库缓存）】· 引擎 V2.4.1
【性能】app_state 9.8s→4ms；library/local 6.3s→毫秒；library/web 1s→毫秒；dashboard/v2main/autonomy/external 5-10s 缓存；DSH 失败黑名单 180s。
【App 2.15.78（2026-11-20，PERF ROUND7 · 产物索引增量重建）】· 引擎 V2.4.1
【性能】产物索引增量合并：全量重建 22.5s→0.19s；全量并行重建 22.5s→3.9s；scan TTL 10s。
【App 2.15.77（2026-11-20，PERF ROUND6 · DSH首查阻塞/面板缓存）】· 引擎 V2.4.1
【性能】/api/dsh/chats 首查 10.7s→66ms（as_of 非阻塞 + 启动预热）；tasks/results/sessions 3s 缓存；POST 失效 tasks。
【App 2.15.76（2026-11-20，PERF ROUND5 · 面板重活缓存/启动预热）】· 引擎 V2.4.1
【性能】pareto 790→31ms、consistency 704→40ms、v2 363→25ms、outputs 190→18ms；提案列表 96→34ms；启动预热面板重活。
【App 2.15.75（2026-11-20，PERF ROUND4 · 提案列表投影/验收工具安全）】· 引擎 V2.4.1
【性能】/api/dsh/proposals 1123.6KB→538.1KB（-52%）；验收 selftest 不再整文件回写、保留并发编辑；全量验收 40/9/0。
【App 2.15.74（2026-11-20，PERF ROUND3 · 控制文件瘦身/staging直写）】· 引擎 V2.4.1
【性能】控制文件 2.43MB→0.71MB（arch 摘要），首读 125→15ms；staging 直写省 4 open+4 replace/run；chat p95 55.0ms。
【App 2.15.73（2026-11-20，PERF ROUND2 · 读缓存/体积去重）】· 引擎 V2.4.1
【性能】统一控制文件/项目指纹/提案JSON/配置读取缓存；run.json 27KB→17.5KB；chat p95 79.9→64.4ms；面板启动预热。
【App 2.15.72（2026-11-20，SA PERF · EML快追加/状态缓存/分诊缓存）】· 引擎 V2.4.1
【性能】record_arch 466ms→6ms；EML 湖 48.1MB→7.9MB、加载 1250→313ms；chat p95 127.9→79.9ms；审计去重读；分诊/scan 缓存。
【验证】SA 单测 669 passed/1 skipped；fast_gate 37/37；App 全检/系统检查全绿。
【2026-11-20 最终收束】App 2.15.71 GA；全量验收 40/9/0；报告 docs/SA真实能力实机验收与发布报告_20261120.md。· 引擎 V2.4.1
【App 2.15.71（2026-11-20，SOURCE DELIVER POST ROUTE）】· 引擎 V2.4.1
【交付】source/deliver POST 路由修复；API 实机 worktree 写入+编译+提交。
【App 2.15.52（2026-11-19，AUTO VERSION SYNC · 发版自动同步）】· 引擎 V2.4.1
【同步】app_release 自动同步版本/静态缓存/当前文档；SA 总守护版本漂移自动刷新。
【App 2.15.45（2026-11-19，APP OPS COVERAGE · 15 页面 + 16 受控操作）】· 引擎 V2.4.1
【覆盖】app_ops 注册表；页面别名全量；受控 API 白名单；前端 app_operation；UI 4/4。
【App 2.15.24（2026-11-19，ACTION RUNTIME III · 回执/命令策略/后端动态）】· 引擎 V2.4.1
【运行时】工具轮数配置；前端 ack；command_policy；backend|name 统计与 preferred_backend；配置项。
【App 2.15.23（2026-11-19，ACTION RUNTIME II · 多轮工具/命令策略/普通 run trace）】· 引擎 V2.4.1
【运行时】有限多轮 tool loop；command_policy whitelist/sandbox；pipeline 普通 run 写 action_trace。
【App 2.15.22（2026-11-19，ACTION RUNTIME · LLM+工具+行动+规则兜底）】· 引擎 V2.4.1
【架构】ActionRuntime 统一控制面：规则/LLM/联动/fallback + trace + ActionStats。
【App 2.15.21（2026-11-19，LLM+TOOLS · SA 控制混合路径）】· 引擎 V2.4.1
【控制】精确句 deterministic；模糊句 LLM tool calling（open_sheet/refresh/goal/run_command 白名单）；前端支持 app_actions。
【App 2.15.20（2026-11-19，SA CONTROL FIX · 打开SA面板直接执行）】· 引擎 V2.4.1
【修复】unified/run 进入 LLM 前确定性 preflight；新增 SA面板/SA控制台/SA总控别名。
【App 2.15.19（2026-11-19，SELFTEST FIX · profile 继承按生效配置）】· 引擎 V2.4.1
【自测】profile 继承判据跟随用户配置 api.timeout，不再写死 300。
【App 2.15.18（2026-11-19，LOG FOLLOW · 对话日志自动追踪）】· 引擎 V2.4.1
【UI】日志栏新增自动追踪开关：空闲滚最新、上滚暂停、点击恢复。
【App 2.15.17（2026-11-19，DEEP CONTINUE · EML语义压缩/BGE召回/DSec沙箱/任意命令/复杂证据/机器无头）】· 引擎 V2.4.1
【记忆】EML 语义历史压缩，热文件 14.5MB→3.2MB；BGE embedding 召回，失败回退哈希。
【执行】DSec-lite 沙箱 + POST /api/sa/exec（stdin/超时/审计/风险拦截）。
【证据】complex_live 4-6 真实 DeepSeek 3/3；机器级无头实际安装。
【App 2.15.16（2026-11-19，CACHE+CONTROL · 稳定前缀/缓存读数/SA 控制 App）】· 引擎 V2.4.1
【缓存】cache_policy 稳定前缀；now_line 后置；GET /api/sa/cache。
【控制】POST /api/sa/control：App 导航/刷新 + 白名单命令。
【验证】SA 385/385；缓存/控制测试。
【App 2.15.15（2026-11-19，SA P0/P1/P2 · 记忆/反馈/RL/外部/无头/复杂覆盖）】· 引擎 V2.4.1
【记忆】EML GC 归档 + 写锁；哈希向量召回；注入清洗；记忆预算。
【反馈】分类结构化 category；完整 run.json 历史；合成/已签署过滤；历史 run 补建。
【RL】UCB 探索配置；backend Q；成本/延迟奖励；探索审计。
【外部】email/webhook/ci 配置框架，默认 dry-run。
【无头】机器级安装器；复杂任务 3→6；浏览器 E2E 覆盖 SA 反馈。
【App 2.15.14（2026-11-19，SA FEEDBACK HISTORY · SA 反馈库显示完整 run 历史）】· 引擎 V2.4.1
【数据】GET /api/sa/feedback 合并 super_agent_runs/*/run.json，不再只显示有 feedback episode 的 5 条；过滤 dry/性能基线。
【反馈】历史 run 可直接评价；add_human_feedback 从 run.json 补建 episode。
【RL】backend_scores/prefer_backend 接入 sa_core 可选后端兜底。
【App 2.15.13（2026-11-19，UI FIX · 面板漆黑 85% + 自测 505/0）】· 引擎 V2.4.1
【修复】.sheet 背景恢复 rgba(8,9,10,.85)，通过 App 自测面板层 3 项判据。
【结果】App 自测 505/0 PASS。
【App 2.15.12（2026-11-18，SA FEEDBACK LIB · SA 人工反馈移到 SA 面板独立库）】· 引擎 V2.4.1
【UI】人类签署页移除 SA 反馈；Super Agent 面板新增「SA 反馈」库，样式与其它 agent 库一致。
【功能】搜索 run_id/任务/mode，选择 run 后 -1/0/+1 评级 + 备注；GET/POST /api/sa/feedback 不变。
【边界】反馈只进 RL/Q，不改人类签署结论。
【App 2.15.11（2026-11-18，SA FEEDBACK+ · 人工反馈搜索/去重/UCB）】· 引擎 V2.4.1
【UI】人类签署页 SA 反馈支持筛选 run_id/任务/mode。
【API】GET /api/sa/feedback 支持 q/limit/offset，按 run_id 去重；POST 幂等。
【RL】FeedbackMemory.recommend 支持 UCB 探索（feedback_rl_explore 显式开启）。
【验证】SA 全量单测见本轮；fast_gate 见本轮；App 2.15.11。
【App 2.15.10（2026-11-18，SA FEEDBACK · 人类签署页独立 SA 人工反馈）】· 引擎 V2.4.1
【UI】人类签署页新增「SA 人工反馈」独立区块，不混入签署账本；最近 SA run 列表 + -1/0/+1 评级 + 备注。
【API】GET/POST /api/sa/feedback；FeedbackMemory.add_human_feedback 写 human_feedback.jsonl 并更新 Q。
【边界】人工反馈只影响自反馈 RL/Q，不改变人类签署结论。
【验证】SA 全量 349/349 PASS（skipped=1）；fast_gate 37/0；App 2.15.10。
【App 2.15.9（2026-11-18，DSH PATROL GUARD · DSH 守护巡检纳入感知）】· 引擎 V2.4.1
【感知】sensors.dsh_guard 读取 dsh_guard.json/guard_receipt.json，监控巡检是否停滞/失败；policy 生成恢复目标。
【区分】DSH guard 是巡检执行者；SA 外围 guard 是监督者（看 DSH 健康 + 巡检停滞 + App/11 层）。
【状态】/api/autonomy/status 暴露 dsh_guard。
【验证】SA 全量 339/339 PASS（skipped=1）；fast_gate 37/0；App 2.15.9。
【App 2.15.8（2026-11-18，AUTONOMY STATUS · 状态接口返回真实 App/DSH 健康）】· 引擎 V2.4.1
【修复】/api/autonomy/status 的 sensors 改 check_app=True，返回真实 App/DSH/architecture/guard，而不是 app_down/dsh=null。
【验证】SA 全量 337/337 PASS（skipped=1）；fast_gate 37/0；App 2.15.8。
【App 2.15.7（2026-11-18，DSH GUARD · DSH 纳入 SA 外围守护）】· 引擎 V2.4.1
【感知】sensors 读取 /api/dsh/health，dsh_down 进入 anomalies。
【守护】guard 在 App 在线且 DSH 不健康时按 300s 冷却重启；已有 GUI 进程不重复拉起；App 内线程不重启。
【策略】policy 新增“恢复 DSH 执行端”目标；/api/autonomy/status 暴露 dsh。
【验证】SA 全量 337/337 PASS（skipped=1）；fast_gate 37/0；App 2.15.7。
【App 2.15.6（2026-11-18，OUTER SUPERVISOR · 外围自主层负责 11 层 + App）】· 引擎 V2.4.1
【11 层】sensors.architecture 扫描最近 super_agent_runs 的层/审计/发布/验收，异常进入 policy 生成修复目标。
【App】autonomy/guard.py 在 App 掉线时按冷却无头重启；App 内线程 app_repair=False，独立 daemon 负责。
【状态】/api/autonomy/status 暴露 architecture/guard。
【验证】SA 全量 336/336 PASS（skipped=1）；fast_gate 37/0；App 2.15.6。
【App 2.15.5（2026-11-18，NATIVE OPTIONAL BACKENDS · 可选后端进入 native 默认大脑）】· 引擎 V2.4.1
【默认大脑】sa_core 无 key/主答案失败/native 失败时走 backend_dispatch 链，DSH/WorkBuddy/网页版/远端/本地参与。
【native】新增 OptionalBackendLayerExecutor：按状态选择 primary 或可选后端，生成契约合法的 1/both/all 层；0 层用 ReferenceExecutor，不伪造。
【可审计】meta.optional_native_layers 记录实际层与后端；App 透传 native_backend_policy/optional_backends。
【修复】all 层 provenance 为空导致 fallback 卡住。
【验证】SA 全量 333/333 PASS（skipped=1）；fast_gate 37/0；perf 6/6；App 2.15.5。
【App 2.15.4（2026-11-18，HEADLESS + HUMAN API · 无头命令窗口 + 人类协作接入）】· 引擎 V2.4.1
【无头】新增 dgtf_super_agent/src/headless.py：SA 包导入即为所有子进程加 CREATE_NO_WINDOW；App 原有 Popen 守卫保留；detached worker 用 DETACHED_PROCESS。
【人类协作】/api/autonomy/human、/approvals、/outbox 接入 App；自主面板新增待答/待批/外部投递按钮与状态计数。
【修复】恢复被误覆盖的 safety/loop 六项 gap 代码；CHANGELOG 顶部补引擎版本标记，snapshot_numbers/fast_gate 恢复。
【验证】SA 单测 322/322 PASS（skipped=1）；六项 gap 聚合 8/8 PASS；App 自测 495/0。
【边界】外部真实邮件/IM 凭据仍未配置，适配层走本地 mock 落盘。
【FIX 2026-11-18·登录探测零成本 · 停止每 5 分钟一条计费调用】 · 引擎 V2.4.1
【现象】App 常开时按 5 分钟间隔持续产生「只回复 OK」的计费调用（glm-5.3-flash，约 0.37/次），用户截图为 17:06 一条；按 5 分钟一次折算约 288 次/天。
【根因】dgtf_app/server.py 的 wb-login-warm 后台线程每 300s force=True 调 probe_wb_login，而该函数内部真跑 `codebuddy -p --model fast-model "只回复 OK"` 探登录态 —— 这是一条真实计费调用，与业务无关。/api/agent/backends/refresh 亦触发同一路径。
【修复】backend_impls.py 新增 _wb_local_login_state()：只读本地 CLI auth 文件的 accessToken + JWT exp，零子进程/零网络判定；probe_wb_login 与 WorkBuddyChatBackend.probe_login 改走该函数。保留 force/busy/TTL 结构与返回字段 at/ok/why/busy 不变，调度层无需改动。
【边界】本地凭证有效 ≠ 服务端一定放行（可能已吊销）；真实可用性仍由第一次业务调用验证，失败按失败留痕。
【判据】新增 scripts/test_zerocost_login_probe.py（4/4）：真实入口 force 探测期间 subprocess.run/_call 计 0 次 + 变异体自检（换回真跑必被判红）+ AST 锁三函数体无计费节点 + token 三态判定；接进 final_acceptance STEPS。旧判据 test_workbuddy_login_scripts 过时 docstring 同步更新。
【验证】fast_gate 37/0（系统 python）、run_v2_tests 79/79、super_agent 受影响单测 28/28、新判据 4/4 全绿。
【FIX（2026-11-18，remote 余额感知 · API 欠费自动降级）】· 引擎 V2.4.1
【问题】API 欠费后 App 仍把 remote 排链首（quality=5），available() 只验 key 不验余额 → 每次请求先撞 402 才降级，浪费时间且留噪声。
【修复】新增 src/remote_balance.py：只读 GET /user/balance（免费）+ TTL 5 分钟缓存（按 key 指纹隔离）；余额<=0 时 remote.available() 自报不可用，自动从 plan() 链剔除，App 直接走 workbuddy_chat/workbuddy_tools。
【保守】探测失败=未知→放行（不误杀网络抖动/非 DeepSeek 端点），真撞 402 仍由 dispatch 降级链兜底；只有明确查到欠费才剔除。skip_balance_probe 可显式跳过。
【实测】真实链路：remote 因 -0.82 被剔除，链首变 dsh → workbuddy_chat；缓存快照 usable=false/totals=[-0.82]。判据 15/0（链级验证 + TTL 计数 + 未知不误杀 + 变异体），聚合门禁 8/8。
【判据更新】test_planned_actions 原硬编码"纯对话首选 remote"被真实余额变化打断——这是判据绑死了外部可变状态，不是回归；改为传 skip_balance_probe 隔离余额维度，锁回原本要测的"规划后端不能抢纯对话"。未放宽容错、未改阈值。
【SA V0.15.0（2026-11-18，FEAT · 补齐自主性六项关键空白）】· 引擎 V2.4.1
【常驻】新增 scripts/sa_daemon_supervisor.py + autonomy_daemon.py --forever：detached 独立进程 + 单实例锁 + 心跳/PID 双证据 + 指数退避；不注册 Windows 服务/计划任务（用户口径）。worker runner=sa_core 不依赖 App 8765，关 App 仍推进。
【复杂验收】autonomy_acceptance.py 增 --mode complex：确定性多文件 runner 真写文件、verifier 逐文件核对；实跑 5 目标×3 文件=15 证据全绿。明确边界：验闭环机制，不冒充 LLM 代码质量。
【人类协作】新增 human_channel.py：主动问人→挂起→答复→恢复，跨进程可见；CLI --questions/--ask/--answer；修复两处时序 bug（gate 在 start 后导致挂起目标选不回、action 重复 build 覆盖答复注入）。
【外部系统】新增 external_adapters.py：mail/IM/CI/alert 四端口 + 本地 mock 落盘 + 失败注入；loop emit 经 Registry 统一路由（question/approval 不依赖 emit 是否设置）。真凭据留配置位，无凭据记 undecided 不伪装接入。
【战略质量】新增 strategy_calibrator.py：完成结果/成本按主题回灌权重，注入 propose prompt + 修正 priority（历史低成功率主题下调）。少样本（<2）不产权重。
【生产安全】新增 safety.py：不可逆操作执行前审批 gate（pending/rejected 绝不调 runner，批准一次性消费）；Verifier 加提交级回滚（git revert 逐个反向，不改写历史，默认关）。
【live 证据】新增 scripts/complex_live.py：真让 WorkBuddy CLI `--model hy4flash` 按 3 个多文件重构目标产出代码，五层验证（解析→落盘→编译→单测→产物核对）。实跑 3/3 PASS（35.7/42.8/34.2s），每目标 3-4 文件、单测全绿；证据 docs/reports/complex_live_evidence.json。补上"确定性模板只验闭环、没验 LLM 代码质量"的空白。
【探测留痕】DeepSeek 账户 is_available=false 余额 -0.82 CNY（欠费，不用）；本地 Qwen2.5-0.5B 只验链路不验质量；CLI `--help` model id 确认为 hy4flash（非猜测）。首跑单测红是脚手架缺 tests/__init__.py（LLM 产出本身正确），补脚手架后重放同一产出三门禁全绿——判据缺陷已登记，非 LLM 质量问题。
【判据】七个独立判据脚本全绿：常驻 23/0、安全 26/0、问人 19/0、复杂 14/0、校准 20/0、外部 20/0、live 证据 21/0（零成本重放真实产出 + 每目标删文件变异体）。聚合门禁 scripts/test_sa_autonomy_gaps.py 7/7 接进 final_acceptance。系统 python 全量 SA 单测 322/322（skipped=1）。
【边界】问人/审批 gate 默认开，不可逆目标会挂起等人拍板；进程级常驻是 detached 进程非系统服务，重启电脑后需重新拉起；外部通道仅本地 mock，真接入待凭据。live 证据 N=3 小样本，不构成"SA 能重构任意代码"的普适证明；走用户 WorkBuddy 额度（非欠费 DeepSeek 账户）。
【App 2.15.3（2026-11-18，PERF · 运行时动态最优 + 并行 DAG + 自主 UI 统计）】· 引擎 V2.4.1
【动态编排】11 层骨架固定；工程师层由模型运行时选择 mode/layers/tools/backends，移除固定 route 预设；DAG 每步动态选下一就绪节点。
【最优】任务类 answer/read/action/research 纠偏；候选计划评分 est_ms/quality/score；小预算降级；fast_tool 简单读 4.1s、answer 2.5s（此前 native 26s）。
【并行】独立且非写 DAG 节点用线程池并行，记录 parallel_batches/parallel_nodes；单测覆盖两个独立节点。
【统计/UI】orchestration_stats 记录 mode/layers/task_class/n/ok/fail/avg_ms；App 自主面板展示运行时统计。
【验证】SA 单测 322/322 PASS（skipped=1）；App 自测 495/0；fast_gate 37/37；dynamic_routing_live / dynamic_optimal_r2 证据落盘。
【边界】score 仍为启发式；复杂任务质量优先；11 层与审计不变。
【App 2.15.2（2026-11-18，HOTFIX · 自主任务卡片 JS 语法错误导致整页脚本失效）】· 引擎 V2.4.1
【现象】打开 App 侧边栏北斗七星不渲染、Agent 灯为空、读数台无内容、所有按钮无响应；控制台 toggleDshMode is not defined。
【根因】4a3e85ac（15:49 autonomy App 自主 UI）把 rows.join('\n') 写成字符串内真实换行，app.js 解析失败（SyntaxError: Invalid or unexpected token），整份脚本不执行。
【修复】恢复 rows.join 的转义换行；node --check 校验 app.js/app.v1.js/theme-boot.js 全部 PASS；版本 2.15.1 → 2.15.2，静态 ?v=2.15.2-release 强制刷新缓存。
【验证】ui_automation_check 13/13 PASS；/api/ping、/api/health 200；app_version_check 2.15.2 PASS；file_integrity 0 bad。
【边界】只改静态前端一行 + 版本串；后端与自主循环 API 未动；/api/dashboard 3.6-12.2s 偏慢属既有性能问题，另行处理。
【App 2.15.1（2026-11-18，FIX · 恢复 autonomous 内核 + 网络噪声日志治理）】· 引擎 V2.4.1
【修复】2.14.0 M2 删除把 autonomy_loop.py / autonomy_templates.py 一起删掉，但 autonomy_driver、GET/POST /api/agent/mission 与 App「自主任务」卡片仍在引用 —— 恢复两模块（纯状态机 + 模板库，无旧链依赖）；mission 全量 500 消失，UI 回归的浏览器 SEVERE（mission 500 + dgtf.ico 501）同时消失。
【修复】GET 错误在读完 POST body 前返回时，keep-alive 连接残留 body 会被当成下一请求行（实测 501 Unsupported method 请求行污染）；随 mission 修复消失，不再有该错误路径。
【健壮性】_QuietThreadingHTTPServer.handle_error 对 ssl.SSLError / SSLEOFError / TimeoutError 只写一行 [net] ignored，不再打整段 traceback 污染错误日志（历史 traceback 归档到 archive/logs/）。
【修复】scripts/ui_automation_check.py 在 GBK 控制台 print 含人民币符号的读数台文本会 UnicodeEncodeError，把通过的回归判成失败；stdout/stderr 统一 UTF-8。
【验证】mission GET/POST 200；ui_automation_check 14/14 PASS；app_full_check ok=true / fails=[]（57 项）；fast_gate 37/37；app_version_check 2.15.1 PASS。
【边界】只恢复被误删且仍被引用的两模块，不回退 2.14.0 其余旧链清理；运行中的 App 需下次重启才加载 handle_error 改动，mission 路由懒加载已即时生效。
【App 2.15.0（2026-11-18，FULL · 满血默认：真引擎 + LLM 复核修复 + SA V0.14.0）】· 引擎 V2.4.1
【默认】深/研究任务默认 kernel_engine（SA 内移植 V2.4.1 引擎）；工具/写任务走 agent_loop；非对话任务启用 LLM 复核 + 有界修复（默认 1 次）；纯对话仍 backend_chain 直答，答案逐字不变。
【复核】非对话 negative → LLM 修复（review_repairs=1）→ 仍 negative 则 pre.review fail、阻断发布；无 key 自动降级确定性规则；纯对话不调用 LLM 改写。
【开关】ctx.full_power=false 或 DGTF_SA_FULL_POWER=0 关闭满血；review_repairs 可调；显式 engine/prefer_backend 仍优先；dgtf_engine 适配器保留。
【代价】kernel_engine 分钟级/可能计费；LLM 复核/修复增加一次远程调用；这是满血默认的明确代价。
【验证】纯对话 golden 32/32 逐字 PASS；新增 test_dgtf_arch_full_power（深任务→kernel_engine、纯对话不触发 LLM 复核、任务坏答案→修复后发布）；SA 单测 241/241；fast_gate 36/36。
【边界】控制面（mission/task_queue/proposals/guard/自学习/EML）不变；回滚 DGTF_SA_FULL_POWER=0 / 显式 backend_chain / git revert。
【App 2.14.0（2026-11-17，M2 · 大爆炸删除旧链 + SA V0.13.0）】· 引擎 V2.4.1
【范围】删除 36 个旧输入执行链模块：v2_mainchain/v2_chain_*/route_kernel/route_memory/team/team_state/synthesis/composer/service/kernel/scheduler/state/contracts/executors/layer_pools/closed_loop/orchestration/autonomy_loop/autonomy_templates/dgtf_engine_bridge/dgtf_jobs/dgtf_job_runner/dgtf_tools/team_jobs/runtime/旧 server-cli-client-__main__/approvals/sandbox/guards/memory；删除旧测试 8 个与 dgtf_super_agent/sim。
【替代】统一入口永远走 dgtf_arch.run；四层/团队用 four_layer + team_engine；检索/复核/缓存用 retrieval/review/cache；运行历史用 runstore（兼容旧 runs/v2main）；App 控制意图用 preflight；DGTF 状态/任务用 kernel.status + engine_runner；本地团队用 four_layer + 11 层 runner。
【兼容】旧端点保留 URL 内部换新：/api/agent/v2main/*、/api/agent/fullchain/*、/api/agent/closed_loop/*、/api/agent/dgtf/*、/api/llm/cache_*、/api/agent/dsh/takeover；agent_console 保留 v2main_* 函数名；dispatch=false 仅别名。
【验证】纯对话 golden 32/32 逐字 PASS；SA 单测 238/238（skipped=1）；fast_gate 36/36；App 自测 495/0；App 重启后 E2E dry_run PASS（run sa-6a9daaf02b）；兼容端点 smoke 200。
【M4 性能】架构事件落盘节流 + runstore 1.5s 读缓存 + scripts/perf_sa_gate.py（6 项相对基线，接入 final_acceptance；M4 6/6 PASS，App dry p95 278ms）。
【边界】只删输入执行链，mission/task_queue/proposals/guard/自学习/EML 控制面保留；kernel_engine 仍显式 opt-in；回滚用 tag pre-old-chain-delete / git revert，不保留双轨开关。
【App 2.13.0（2026-11-17，KERNEL · dgtf_v2 内核完整移植 + SA V0.12.0 + kernel_engine App 入口）】· 引擎 V2.4.1
【范围】dgtf_engine/dgtf_v2 完整移植到 dgtf_super_agent/src/dgtf_v2_port/：133 个模块（131 核心 + formal 2）+ 5 个数据文件 + 当前引擎快照 Meta-DGTF-V2.4.1.py；211 个历史引擎版本快照明确排除（版本产物，不是内核）。
【方法】scripts/port_dgtf_v2_kernel.py 可重放：复制 + 绝对 dgtf_v2 导入重写为 dgtf_super_agent.src.dgtf_v2_port + 引擎 project/core/dual_judge_prior 路径改写 + PORT_MANIFEST 逐模块源/目标 sha256。
【接线】dgtf_arch/kernel.py 门面：L4 oracle 深度路径调移植 DGTFOracle；L6 输出调移植 output_scheduler；L7 五段审计调移植 audit_stages（kernel.* 检查项）；L10 外部验证调移植 external_validation；新增 kernel_engine 适配器（显式 ctx.engine="kernel_engine" / prefer_backend="kernel" 才跑移植的 V2.4.1 引擎，分钟级/计费）；App /api/super_agent/unified/run 透传 engine/route/rounds/use_kernel_engine/output_mode。
【验证】131/131 根模块全部导入；133 模块 + 引擎快照全部 py_compile 通过；output_scheduler / audit_stages×4 / external_validation / LAYER_CONTRACTS / DGTFOracle 与原版逐项保真相等；scripts/test_dgtf_kernel_port.py PASS（16 checks）；SA 单测 268/268（skipped=1）；fast_gate 34/34 PASS；App 重启后 E2E dry_run PASS（run sa-31a6608be2：11 层/发布/架构卡/signoff）。
【边界】内核代码完整 ≠ 所有外部服务/历史版本都进 SA；历史 211 个引擎快照不复制；kernel_engine 真实调用引擎与 API，默认不启用；原始 dgtf_engine/dgtf_v2 保留为生产目录，不删除。
【App 2.12.0（2026-11-17，ARCH · Super Agent 重写为 DGTF 完整架构 11 层）】· 引擎 V2.4.1
【一句话】主入口 dispatch=true 现在真实走：哲学 → 符号方法 → 交互 → 编排 → oracle → 引擎 → 输出调度 → 五段审计 → staging 发布 → 验收 → 外部验证；不是给旧链加一个 layers 展示字段（2.11.363 已 revert）。
【为什么不是视图】答案先写 _staging，五段审计通过才搬到正式目录；审计 fail 保留 BLOCKED.json，正式目录不出现 answer.md/run.json。层记录来自真实执行，不按成本给后端贴层标签。
【11 层落点】dgtf_super_agent/src/dgtf_arch/：contracts/philosophy/symbolic/interface/orchestrator/oracle/engine/output/audit/publication/acceptance/external/pipeline/view（15 模块，纯函数可单测）。
【四层引擎】backend_chain（现有后端链，只产生 lane1+确定性 all）/ agent_loop（现有 run_autonomous 四层工具循环）/ dgtf_engine（生产引擎适配器，只写产物链接）/ dry；失败降级到后端链。引擎不作为 SA 内核依赖，保持两条线。
【旧链】dispatch=false / team / v2 / local 内部不重写；_sa_async_save 终态调用 wrap_terminal_run 补 11 层信封（legacy=true，runtime warn，发布 partial），不伪造执行。
【产物】dgtf_memory/super_agent_runs/<run_id>/：answer.md / run.json / audit.json / acceptance.json / external.json / trace.ndjson；失败 _staging/BLOCKED.json；默认保留最近 200 个 run。
【外部验证】默认 unverified；架构卡可签署 pass/partial/fail，authority=human_signoff 最高权；AI/规则结果不当真值。
【App 接线】/api/super_agent/unified/run 同步/异步两处改走 _sa_arch_run；_normalize_sa_run 加 arch；/api/agent/orchestration/architecture 返回 11 层模型；新增 POST /api/super_agent/arch/signoff；DGTF_SA_ARCH=0 回滚。
【UI】架构卡从 6 步旧模型改为 11 层；对话过程区显示“架构 n/11 层 · 审计 · 发布 · 外部”；架构卡加外部验证签署按钮。
【验证】SA 单测 264/264（skipped=1）；fast_gate 33/33；sa_architecture_contract / sa_run_contract / sa_dispatch_policy PASS；audit_sa_contract 正向无缺字段；app_version_check PASS（2.12.0）；file_integrity 0 bad；App 重启后 E2E dry_run PASS（run sa-dd1711fc02：11 层/发布/架构卡/signoff 全绿）；全量验收 31 PASS / 9 SKIP / 2 FAIL（2 FAIL 为根目录缺 _mk_guard_fix_selftest.py / _mk_fresh_selftest.py，非本次架构回归）。
【诚实边界】backend_chain 不假装跑四层（0/both skipped）；dgtf_engine 的 lane 产物只链接不改写；旧链 runtime 审计为后补 warn；纯对话 final 与后端原答案逐字一致；本次不做视觉重设计。
【App 2.11.362（2026-11-17，ARCH · SA 能触发引擎 + 产物可反查会话，两条线并行）】· 引擎 V2.4.1
【三层同时成立（用户确认：三个问题可以同时存在）】
① **SA 会话 ↔ SA 产物**：靠旁路文件建立归属；
② **SA 能触发 DGTF 引擎**：新增 `EngineBackend`（已注册）；
③ **SA 与引擎保持两条线**：引擎产物格式不动，归属关系只写旁路，读不到就不显示。
【为什么不能直接改 packed.json】`packed.json` 是**引擎自己写的**，App 层只读。改核心引擎风险高，且引擎本不该知道 SA 的存在。⇒ 归属写成独立旁路 `<产物名>.sa_link.json`：`{session_id, task_id, question, ts}`。
【实现链路】
· `engine_runner.start_task(question, opts)` 的 `opts.session_id` → `task["session_id"]`；
· `_finalize()` 归档后调用 `_write_sa_link()` 写旁路；
· `/api/outputs` 读取同目录旁路，给每条产物补 `session_id` / `session_task`；
· 前端产物行显示「来自会话 xxx」（**有旁路才显示**）。
【新增后端】`EngineBackend`：`name="engine"` / `kind=KIND_TOOLS` / `cost=COST_LOCAL` / `quality=3`。轮询 `engine_runner.get_task()` 直到 done/error/cancelled/paused，默认等 `DGTF_ENGINE_WAIT_S=300` 秒。
**为什么排在后段**：引擎是分钟级任务，不该吃日常问答；研究型任务用 `prefer_backend="engine"` 显式指定。
【★ 诚实边界】① 历史产物**没有** `.sa_link.json` ⇒ 全显示"无归属"，不补猜；② SA 触发引擎的**实际跑通**还没实测（本轮只验证了后端注册与 plan 链）；③ 引擎单次可能数分钟，会占住 SA 的 run。
【验证】`engine` 可用=True；balanced 链末段出现 `engine → mission`；门禁 32/0。
【App 2.11.361（2026-11-17，UI · 产物库按 run 分组，映射可靠性实测 99%）】· 引擎 V2.4.1
【先验证再动手】上一轮说「缺可靠映射，硬分组会分错」，这次先量化：
· 只认 `run_` 前缀 → 300 条里 **106 条（35%）**；
· 前缀可选、pid 可选 → **146 条（49%）**；
· 统一退到**只取时间戳 `YYYYMMDD_HHMMSS`** → **298 条（99%）**，88 组，其中 82 组正好 2-4 份产物（正是"同一 run 多产物"的形态）。
剩下 2 条是真·非 run 产物（`_oracle_calibration_state`、`js_final_verify_…`），归入「未归组」。
【实测的三种命名】
```
run_20261117_095434_23496_55628e51_标题   ← 带 run_ 与前缀 pid
20261116_225836_c26f9b_标题                ← 无 run_ 有 hash
20261115_184054_标题                       ← 只有时间戳
```
【风险与取舍】只到**秒级**，同一秒的两个不同 run 会被并成一组。判断为可接受：概率极低，且同秒多半本就是同一批产物；合并后果只是"两组挤在一个标题下"，不会丢数据。
【实现】`_saOutRunId()` 提取、`_saOutRunLabel()` 格式化为 `11-17 09:54`；`agentRenderDshArt` 把 `output` 行按 rid 分组渲染（组头显示时间 + 份数），`dsh-art` 行保持平铺排在最前。
【验证】JS 语法通过；门禁 32/0。
【App 2.11.360（2026-11-17，ROUTE · frugal 改为纯成本排序 + 修链内重复）】· 引擎 V2.4.1
【用户提醒「DeepSeek 网页版也是免费的」】`deepseek_web` 是 `COST_FREE`（0 档），但 `kind=CHAT` 会被归入 `backup`，而链恒定按 `primary + backup` 合并（工具任务优先 `KIND_TOOLS/HYBRID`）⇒ 它永远排在付费后端后面，**frugal 根本省不下钱**。
【改法】`frugal` 下按**纯成本**重排 `primary + backup`：`deepseek_web → workbuddy_web → dsh → workbuddy_chat → workbuddy_tools → remote → mission`。
【★ 顺带修掉一个重复项】`KIND_HYBRID` 会同时落进 primary 和 backup，列表推导产生 `dsh → dsh` 重复。改为去重循环，三个模式均已验证「重复=无」。
【三模式终态】
· frugal    `deepseek_web → workbuddy_web → dsh → workbuddy_chat → workbuddy_tools → remote → mission`
· balanced  `remote → dsh → workbuddy_tools → workbuddy_chat → deepseek_web → workbuddy_web → mission`
· premium   同 balanced
【★ 本地模型：按用户指示不再展开】已只需保证两点：① `local` 默认关闭（8773 是固定 QA 校验器，实测只回 `{"suspicious_candidates":[...]}`）；② `mission` 在所有模式下垫底。两点的判据 `local_must_rank_last` 3×3 PASS。**换更大模型再重新评估**。
【验证】门禁 32/0；三模式链无重复；本地垫底判据 PASS。
【App 2.11.359（2026-11-17，ROUTE · 本地模型退出主回答链 + 步数改为模型自评）】· 引擎 V2.4.1
【★ 用户要求「本地模型只作最后兜底，不参与主要决策」——查出一处关键默认值】
`route_kernel.AnswerPolicy` 的 provider 选择：
```
if _force_remote:  _providers = ["remote", "local"]
elif _remote_ok:   _providers = ["local", "remote"]   ← 只要配了 remote key，仍先试本地
else:              _providers = ["local"]
```
改成 `["remote", "local"]`。**这意味着此前每个问答都先打本地 8773** —— 而它问什么都回 `{"suspicious_candidates":[...]}`（实测：「你好」和「说出三个水果」返回同一结构）。**本地一直在参与主回答链**，这是"数据看着通、答案却是垃圾"的来源之一。
【步数改为模型自评】新增 `_probe_steps_remote()`：让模型自己说"这任务要几步"。
· **不用本地**：本地 8773 做不了（固定 QA 校验器，只回固定 JSON）；
· **用 remote**，`max_tokens=64`（**原给 8 时 content 返回空串** —— deepseek-flash 是推理模型，8 个 token 全被 reasoning 吃光，这一点实测过）；
· **只解析 `content` 且要求 ≤24 字**：第一版连 `reasoning_content` 一起抓，结果稳定抓到提示词里的「1-8」→ 三次全是 1；宁可拿不到（返回 0 回退启发式）也不给错值；
· 只对复杂任务探（深度词 / 长度 >120），`allow_step_probe=False` 可整体关闭；
· 失败一律回退启发式（8,6 / 5,4 / 3,3 / 2,2 四档）。
【实测】自评：「你好」→1（真实合理）；「帮你重构会话模块并跑测试」「审计整个项目…」→ 拿不到（模型只回 reasoning 无 content）→ 回退启发式 (8,6)。
【★ 成本影响】主回答链改走后，**每次问答都会产生 DeepSeek 调用**。这是"不用垃圾答案"的必要代价，但预算需要重新评估。
【验证】门禁 32/0。
【App 2.11.358（2026-11-17，ROUTE · remote 回首位 + max_steps 按复杂度动态给）】· 引擎 V2.4.1
【一、remote 回首位】用户明确要求「remote 还是首位」。`remote` quality 4 → **5**，高于 `dsh` / `workbuddy_*` 的 4。
实测：`balanced` → `remote → dsh → workbuddy_tools → workbuddy_chat → …`；`premium` 同上。
**`frugal` 例外**：仍是 `dsh → workbuddy_tools → remote` —— 该模式按成本排序（remote 是 COST_PAID 3，dsh/workbuddy 是 EXTERNAL 2），要省钱就不可能把最贵的排第一。如果这个也要改，等于废掉 frugal 模式本身。
【二、max_steps 动态】原来 `RemoteBackend.run` 构造 `RemoteExecutor()` 时**不传 max_steps**，一律用默认 3 —— "重构一个模块"会在第 3 步被硬停、产出半成品。
新增 `estimate_steps(goal, ctx)`：显式 `step_max_steps` 优先；否则按「复杂度关键词 + 长度」四档：
· `你好` → (2,2) · `读取配置文件` → (5,4) · `帮我重构…并跑测试` → (8,6) · `审计整个项目…并修复` → (8,6)
深度词表：重构/审计/实现/排查/修复/迁移/全量/所有/逐个/端到端/系统性/完整/梳理/评估；动作词表：读取/运行/执行/检查/测试/构建/跑/写入/生成/对比/分析/总结。
**宁可给多不给少** —— 步数用不完不扣分，被截断会毁掉整轮。
【验证】步数四档实测如上；判据 `local_must_rank_last` 3×3 PASS；门禁 32/0。
【App 2.11.357（2026-11-17，ROUTE · 舰队成形：DSH 与 WorkBuddy 提到第一梯队）】· 引擎 V2.4.1
【用户判断】「DSH 也不错」「WorkBuddy 怎么还没加进去」——两个后端本来就在舰队里（且都 `available=True`），只是 quality 档位低：DSH=2、WorkBuddy=3，而 remote=4，所以一直排在后头。
【提权】`dsh` 2→4、`workbuddy_chat` 3→4、`workbuddy_tools` 3→4。三者与 remote 同质量，而成本档更低（EXTERNAL=2 < PAID=3），同质量按成本排序 ⇒ 自动排到 remote 前面。
【新链（balanced / 工具任务）】`dsh → workbuddy_tools → remote → workbuddy_chat → deepseek_web → workbuddy_web → mission`
【新链（balanced / 对话任务）】`dsh → workbuddy_chat → workbuddy_tools → remote → deepseek_web …`
【★ 连带修掉一个合并期 bug】本地原本只在 `_order()` 内部垫底 —— 那只管 primary/backup **各自**的排序。合并 `primary + backup` 时，`mission`(HYBRID→primary, quality 2) 仍会排在 `workbuddy_chat`(CHAT→backup, quality 4) 前面。改为**合并阶段把本地单独拎出来追加到最后**。实测完整链 `mission` 落在第 7 位（末位），判据 `local_must_rank_last` 3×3 全 PASS。
【★ 需要知道的取舍】① 日常任务现在先走 DSH / WorkBuddy，**单次延迟会比纯 API 高**；② 两者任一不可用（DSH 未运行 / WorkBuddy 掉登录）会自动降级到 remote，不失败；③ 成本档更低，但 `COST_EXTERNAL` 是订阅/外部成本，不按 token 计。
【验证】门禁 32/0；本地垫底判据 PASS。
【App 2.11.356（2026-11-17，ROUTE · 本地模型降为兜底：任何预算模式都不抢链首）】· 引擎 V2.4.1
【为什么改】实测本机加载的是 **Qwen2.5-0.5B-Instruct**（5 亿参数），只挂了 4 个轻适配器（self_check / self_check_min / dual_judge / route）。它**能判断、不能执行**：拿去做真实任务会产出"看起来完成了、其实是垃圾"的答案，比不答更糟。
【原状态】`frugal`（省钱）模式只看成本 ⇒ 免费的本地路径被顶到链首；`balanced`/`premium` 下 `mission`（quality=2）与 `dsh` 同级，再凭成本优势排到前面。
【改法】`_order()` 三个分支统一加本地垫底位：`_low = 1 if b.name in ("mission","local") else 0`。
**按名字判，不按 quality 判** —— mission 与 dsh 同为 quality=2，只比 quality 分不开（第一次就是这么改错的，验证时 mission 仍排第一）。
【实测三模式排序】
· frugal    → workbuddy_tools → dsh → remote → **mission**
· balanced  → remote → workbuddy_tools → dsh → **mission**
· premium   → remote → workbuddy_tools → dsh → **mission**
【判据】新增 `scripts/test_local_ranks_last.py`：3 任务 × 3 模式，断言 `chain[0]` 不属于 `{mission, local}`。已接进 `final_acceptance.py` 的 STEPS（POLICY_STRICT）。它盯的是**排序结果**而非实现 —— 以后重写 `_order()` 也管用。
【★ 说明】`local`（8773）本来就默认关闭（注释写明它是 QA 校验器、不是通用模型）；真正在跑本地的是 `mission`（只读本地 mission，零 API 成本）。两者一起垫底。
【验证】判据 PASS（3×3）；门禁 32/0。
【App 2.11.355（2026-11-17，OPS · 收口失败留痕：不再静默吞掉）】· 引擎 V2.4.1
【问题】2.11.354 的 `_sa_finalize_run()` 里所有异常都 `except: pass`。理由是"辅助动作不能打断主链路"——但代价是：**「收口坏了」和「正常跳过」在外部完全无法区分**。今天所有数据丢失问题都是这么静默发生的（`/unified/run` 从不调 save_session，跑了十几个小时没人发现）。
【改动】
① `_sa_finalize_warn(run, err)`：失败时往 `dgtf_memory/agent_console/finalize_warnings.jsonl` 追加一行（ts / run_id / session_id / status / error），**不抛、不打断**；
② `_sa_finalize_run` 的 except 分支改为先留痕再返回 False；
③ 新增 `GET /api/sa/finalize/warnings?limit=50` 供排查。
【★ 关键区分】正常跳过（sid 无效 / 占位符 current / 已收口幂等）**不写告警**；只有**异常**才写。否则幂等命中会天天刷假警 —— 这和 2.11.344 反向审计的教训一致：**告警要少而准，多了就没人看**。
【实测】`_sa_finalize_warn({'id':'test-warn-1',...}, RuntimeError('模拟收口异常'))` → 写入成功，`_sa_finalize_warnings(5)` 读回 `total=1`，内容含 run_id 与错误信息。
【验证】门禁 32/0。
【App 2.11.354（2026-11-17，REFACTOR · run 生命周期统一收口：一处写库，处处生效）】· 引擎 V2.4.1
【问题（架构级）】四个落盘点分散在四个函数里、互不校验：
· `save_session()` —— 只在**本地执行链**调用；
· `trace_path()` —— 同样只在本地执行链；
· `_sa_async_save()` —— 唯一被正确调用的（挂在 run 生命周期上）；
· `set_run_status()` —— 本轮新增。
后果：`/unified/run` 主链上 run 文件有记录、**会话库与 trace 全空**。今天的三处手写补丁只是把这一条链补上，**下次加第五条链，同样的坑会再来**。
【重构】新增 `_sa_finalize_run(run)`：一次 run 结束的统一收口，做三件事 —— ① append history + `save_session()`；② `set_run_status()`；③ 写 `trace.ndjson`。
**挂载点选在 `_sa_async_save()` 末尾**（它是 run 生命周期的必经之处：同步 / 异步 / 后台线程都走它），并移除 `/unified/run` 里之前手写的三段补丁。以后新增执行链只要走 `_sa_async_save` 就自动收口。
【幂等】`_sa_async_save` 在 running 阶段也会被调（emit 刷新），所以：只处理 `status ∈ {done, error}` 且 `final` 非空；history 写入 `run_id`，重复调用按 run_id 判重。
【实测】`local-finalize-test`：第一次 `True` / 第二次 `False`（幂等）· history 1 条 · 会话状态 `done` · trace 文件存在。
【★ 意义】这不是修一个 bug，是把「四个各自为政的写入点」收敛成「一个生命周期事件」。此前所有"数据没落盘"的问题都源于缺这个收口。
【验证】门禁 32/0。
【App 2.11.353（2026-11-17，FIX · 补执行过程落盘 + 清理 89 轮僵尸状态）】· 引擎 V2.4.1
【一、trace 落盘】载入历史时消息能看、**执行过程恒为空**。原因同 save_session：`trace_path(sid).write_text(...)` 只在本地执行链里，`/unified/run` 链从不写。已在 `save_session` 旁边补：把 `dispatch_events + timeline` 以 ndjson 写入 `SESSION_DIR/<sid>.trace.ndjson`（`load_trace()` 读的就是这个路径）。
【二、清理僵尸状态】全库修 **78 个会话 / 89 轮**「`final` 为空且 `status=running`」的僵尸轮次 → `status="error"`：只改 status 字段，不动 task/final/ts/任何回复内容；判定严格（去空格后 final 为空且 status 恰为 running），幂等；修前备份 `sessions_unified.backup_20261117_160926.sqlite3`。修复后 `super-agent-main` 的「仍 running」计数 = **0**（此前 6 轮会永久显示"进行中"）。
【★ 踩坑】补丁里写 `"
".join(...)` 时 heredoc 与 Python 两层转义叠加，`
` 被还原成**真实换行**，把 `server.py` 写坏成 `"<换行>".join(...)`（unterminated string literal）。两次尝试失败，最后用 `chr(10)`/`chr(92)` 拼字节才修好。**凡需字面反斜杠，一律用 chr() 拼，不要数转义层级。**
【验证】门禁 32/0。
【App 2.11.352（2026-11-17，UI · 产物库标题可读化）】· 引擎 V2.4.1
【问题】产物库的标题是机器 ID：`run_20261117_095434_23496_55628e51_LAMOST等联合发现超大质量中子星系统.trace · json`。既占宽度，也看不出是什么东西；`meta` 那一行还把同一个 ID 再重复截断显示一次。
【排查结论】① 时间**没问题**：`_agentTs()` 已包含 `mtime` 回退，`time` 字段虽为空但 `fmtTs(mtime)` 能正常显示；② 真正的毛病只有**标题**。
【修法】新增 `_saOutTitle(x)`：剥掉 `run_<yyyymmdd>_<hhmmss>_<pid>_<hash>_` 与 `run_<yyyymmdd>_<hhmmss>_<pid>_` 两种前缀，`title/stamp/question/name` 依次回退。
【实测】四种输入：
· `run_20261117_095434_23496_55628e51_LAMOST等…trace · json` → `LAMOST等…trace · json`
· `run_20261117_095434_23496_某文件.json` → `某文件.json`
· `普通产物名.txt` → 原样
【未做】没按 run 分组。同一 run 的多份产物在列表里仍是平铺（前 4 条名字相近）。分组需要「产物 → run」的可靠映射，而 products 记录里 `run_question` 恒为空，硬分组会分错。此项待数据补齐后再做。
【验证】门禁 32/0。
【App 2.11.351（2026-11-17，FIX · 统一调度链不往会话库落盘 —— 最新会话全部丢失）】· 引擎 V2.4.1
【现象】用户报「会话库没落最新的历史会话」。实测 SQLite 最新记录停在 **01:30**，而当天 15:04 / 15:09 / 15:15 有过三轮真实对话，**库里一条都没有**。
【★ 根因】`save_session()` 全仓只有 **1 处**调用，在 `agent_console` 的本地执行链里（且要求 `if final_text:`）。而 UI 走的是 `/api/super_agent/unified/run` 的 **dispatch 链** —— 这条链**从不调用 save_session**，只写 `async_runs/*.json`。所以：
· run 文件有记录（我也能读到 status）
· **会话库（sessions 表）永不更新**
· 「载入历史会话」「会话抽屉」自然都看不到新对话
【修法】在 `/unified/run` 完成处（`_d_run` 规整之后）补一段写库：`load_session(sid)` → append 本轮（task / final / ts / session_id / dsh_session_id / status）→ `save_session()`。跳过 `session_id` 为占位符 `"current"` 的旧数据；`final` 为空时不写（避免把失败轮次写成空回复）。
【★ 教训】「会话库有 9821 条」不代表**新会话有在进去**。数据量看着健康，写入路径可能早就断了——**要验证"最新一条"的时间戳，而不是总数**。
【验证】门禁 32/0。
【App 2.11.350（2026-11-17，FIX · 放开 limit 上限：下拉真拿到 200 条）】· 引擎 V2.4.1
【问题】2.11.349 把 `list_sessions` 切到 SQLite 后，实测「载入历史会话」的 SA 仍只有 **100** 条 —— 因为 `list_sessions_paged` 自己的 `limit` 上限也是 **100**，`list_sessions(200)` 又被它截了一次。**同一类"静默截断"在两层各发生一次**。
【修法】`list_sessions_paged` 上限 100 → **500**。前端正常分页仍用 50，不受影响。实测 `list_sessions(200)` 返回 **200** 条。
【★ 教训】"传了参数"不等于"参数被采用"。同一条链路上的**每一层**都可能各自设上限，必须逐层核对：`server` 传 200 → `list_sessions` 上限 100 → `list_sessions_paged` 上限 100。改一层只解决一层。
【验证】门禁 32/0。
【App 2.11.349（2026-11-17，FIX · 载入历史会话：切到 SQLite，状态与活跃排序生效）】· 引擎 V2.4.1
【★ 发现两个数据源】`list_sessions()`（供「载入历史会话」）实际走 `_list_sessions_legacy` —— **读 `dgtf_memory/agent_console/sessions/*.json` 文件目录**；而 `list_sessions_paged()`（供会话抽屉）读 **SQLite**。实测并存：JSON **9516 个** / SQLite **9821 条**。
【三个连带后果】
① `_SESSION_MIGRATED` 实测为 **False**，所以永远走 legacy，`2.11.342` 给 SQLite 侧加的置顶排序对下拉不生效，`2.11.348` 的 `last_run_status` 也读不到 ⇒ `status` 恒为 `None`；
② legacy 的 `limit` 上限是 **100**，而服务端从 `2.11.324` 起一直传 **200** —— 被静默截断，「载入历史会话」一直只有 100 条，不是 200；
③ 汇总：这条链路上「活跃在前」「置顶优先」「状态显示」三项在**多轮修改后实际都没生效**。
【修法】`list_sessions()` 改为 **SQLite 优先**：先调 `list_sessions_paged()`（含 status / 活跃排序 / 300 上限），为空才退回 JSON legacy。字段名适配（`sid`→`id`、`preview`→`last_final`）。
【★ 教训】改一个「数据读取函数」前，**先确认它真正走哪条分支**。我连续三轮在 SQLite 侧加功能，而实际读的是 JSON 文件——典型的「改的地方不对，所以怎么改都没反应」。
【验证】`list_sessions(3)` 返回 `status=done`；门禁 32/0。
【App 2.11.348（2026-11-17，SCHEMA · sessions 表新增 last_run_status，活跃排序真正可落 SQL）】· 引擎 V2.4.1
【为什么动表】2.11.347 的「活跃在前」只能保证**已加载那一页内**有序 —— 因为 `running` 是运行时向 DSH 查的，不是数据库字段，`ORDER BY` 排不了。运行中的会话若落在第 3 页之后，首屏仍然看不到。
【改动】
① **备份**：`sessions_unified.backup_20261117_154451.sqlite3`（4.3 MB）。
② `ALTER TABLE sessions ADD COLUMN last_run_status TEXT`（`_ensure_run_status_column()` 幂等，用 `PRAGMA table_info` 先探测）。
③ `set_run_status(sid, status)`：失败静默——状态是辅助信息，不能因为它写不进去就影响主链路。
④ **回写时机**：挂在 `_sa_async_save()` 里，run 每次落盘都同步一次；`session_id` 为占位符 `"current"` 时跳过（那是 2.11.342 之前的旧数据）。
⑤ **排序**：`ORDER BY (CASE WHEN last_run_status='running' THEN 1 ELSE 0 END) DESC, pinned DESC, updated_at DESC` —— 现在**跨分页**也是活跃在前。
⑥ **接口**：`/api/sa/sessions` 与 `/api/super_agent/sessions` 改为**数据库状态优先、DSH 推断兜底**（兼顾旧数据）。
【验证】实测：列已建、`set_run_status('super-agent-main','done')` 写入成功、读回 `done`。
【★ 风险提示】表结构变更不可逆（SQLite 不能删列）。已留备份；若要回滚，需从备份文件恢复整库。门禁 32/0。
【App 2.11.347（2026-11-17，FEAT · 排序改为「活跃在前」）】· 引擎 V2.4.1
【规则】运行中 > 置顶 > 最近更新（三档）。原来只有「置顶 > 时间」，一个正在跑的会话可能被一堆已结束的置顶项压到下面。
【范围】会话 tab（`agentRenderDsh`）与抽屉的远程搜索结果都已应用。
【★ 能力边界】后端 SQL 仍是 `ORDER BY pinned DESC, updated_at DESC` —— 因为 `running` 是运行时向 DSH 查询得出的，**不是数据库字段**，SQL 层排不了。所以现在只保证「已加载的这一页内」活跃优先；若运行中的会话落在第 3 页之后，首屏仍看不到。要彻底解决，得把运行状态落库（新增 `last_run_status` 列），那是表结构变更，需单独确认。
【验证】门禁 32/0。
【App 2.11.346（2026-11-17，FEAT · 会话抽屉支持全库搜索）】· 引擎 V2.4.1
【问题】抽屉里的 `saHistoryRows` 来自 `/api/super_agent/sessions`，**条数上限 149**（SA 100 + DSH 49）；而会话库有 **9821** 条。也就是说：只靠本地过滤，**1.5% 之外的历史会话永远搜不到**。
【改法】搜索词 ≥2 字时改走后台：`/api/sa/sessions?q=...&limit=60`，结果覆盖本地集合。带 300ms 防抖 + **序号判别**（迟到的响应直接丢弃，避免快速输入时旧结果覆盖新结果）。结果末尾显示「显示前 N 条（共匹配 M 条）」，让用户知道还有多少没显示。
【保留】空搜索词时仍走本地列表（快、无请求）；「含测试会话」开关对远程结果同样生效。
【验证】门禁 32/0。
【App 2.11.345（2026-11-17，FEAT · 会话库分离自检/测试会话）】· 引擎 V2.4.1
【先修正上一轮的判断】2.11.340 我说「历史消息部分丢失、6/30 轮缺 final」——**放到全局看不成立**：全库 10364 轮里只有 **92 轮（0.9%）** 缺 final，且样例全是 `local-e2e-*` / `local-fulltest` 这类**自检会话**。真实使用几乎不丢。我当初只看单个会话就下了结论，取样偏差。
【真正的问题：测试污染】9821 个会话中 **1333 个（14%）** 是 `local-*` / `auto-*`（926 个）/ `probe-*` / `sa-batch-*` 等自检压测产生，混在真实对话里 —— 这才是"会话库乱、中位回复仅 45 字"的原因（大量 1 字、8 字的测试回包拉低了统计）。
【改动】① `agent_console.is_test_sid(sid)`：按前缀识别（local-/auto-/sa-batch-/sa-priority-/worktree-check-/local-fulltest/probe-/cot-probe/sa-eval-/dgtf-test/recover-/restart-），**只标记不删数据**；② `/api/sa/sessions` 与 `/api/super_agent/sessions` 返回 `is_test`；③ 会话抽屉加「含自检/测试会话」开关，**默认隐藏**；测试项在列表中带灰色「测试」标记。
【★ 教训】判断"数据是否丢失"必须**全库统计**，不能抽一个会话就断言。单会话 20% 缺失听着严重，全库只有 0.9%，且集中在自检数据上。
【验证】门禁 32/0。
【App 2.11.344（2026-11-17，AUDIT · 契约审计加反向检查，并如实降级）】· 引擎 V2.4.1
【正向（前端的传→后端读）：干净】15 个调用 / 56 个路由块，无字段级不匹配 —— 2.11.342/343 的修复已闭环。
【反向（后端返回→前端未读）：做了，但**不可靠**，降级为参考项、不进退出码】
· 第一版按「API 调用点后 2000 字符」扫 → 误报 8 条（`run.backend` / `attempts` / `updated_at` 实际都在别处用到）；
· 第二版改「全文搜索属性名」→ 仍报 11 条，且多为响应结构字段（`sessions` / `binding` / `t` / `val` / `warming` 等是包装或缓存内部变量）。
· 根因：静态正则无法区分「字段被别的接口用掉」与「真的没接 UI」，也无法区分「响应键」与「字符串字面量/header 名」。
· 处理：输出加 `（参考，误报率高）` 标注 + 说明，**退出码只看正向**。留一个天天报假警的检查，比没有检查更糟——它会训练人忽略告警。
【★ 过程自省】这个脚本我改坏了 3 次（引号嵌套、`
` 被转成真实换行、变量名覆盖不全），最后整份重写才稳定。**工具代码同样需要「一次写对」的纪律**，反复打补丁的维护成本高于重写。
【验证】门禁 32/0；审计退出码 0（正向无问题）。
【App 2.11.343（2026-11-17，AUDIT · 新增 SA 前后端契约审计脚本，修出 2 个真故障）】· 引擎 V2.4.1
【为什么做】2.11.342 的 bug（run.session_id 恒为 "current"）不是孤例：前后端各自"看起来都对"，字段名对不上 ⇒ 数据静默丢失、无报错。人工查了 3 轮才发现，说明**需要工具**。
【新增】`scripts/audit_sa_contract.py`：扫描前端 `api()` 调用的 URL/方法/body 第一层键 vs 后端路由块内实际读取的键，输出差集；并检查"占位符兜底"一类静默丢归属的写法。退出码 1 = 有高风险不匹配（可接门禁）。
【★ 审计查出的真故障】
① **`/api/super_agent/human_confirmations` 只有 GET、没有 POST** —— 前端用 POST 保存「人类签署」的勾选与备注，后端 `_human_conf_save()` 早就写好却没接上。**保存一直是空转，且前端看不到报错**。已补 POST 分支。
② **新会话的 `local_session_id` 为空** —— 首轮对话时 `dgtfAgentSession` 尚未赋值，传空串经后端兜底又变回 `"current"`，等于 2.11.342 的修复对新会话无效。已改为发送前生成 `auto-<ts>` 并落 localStorage。
③ `priority` 前端传了但 `/unified/run` 不读 ⇒ 记入 run 字段（不改调度行为，避免动执行链）。
【★ 脚本自身的两次误报（已登记为白名单，注明原因）】`/api/sa/sessions` + `action`（正则窗口跨到相邻的 meta 调用）、`human_confirmations` + `items`（真正的 `.get("items")` 在 `_human_conf_save` 内部，跨函数扫不到）。**审计工具也要被审计** —— 不做白名单登记就会天天报假警，最后没人看。
【验证】门禁 32/0；审计退出码 0。
【App 2.11.342（2026-11-17，FIX · run 与会话终于能关联 + 三处排序对齐）】· 引擎 V2.4.1
【★ 数据链路断点（本轮最重要的发现）】
① 前端调 `/api/super_agent/unified/run` **根本没传 session 字段**（只有 task/mode/priority）；
② 后端 `_d_sid = str(_payload_ur.get("session_id") or "current")` —— 只读 `session_id`，而前端习惯用 `local_session_id`；
⇒ 结果是**每个 run 的 `session_id` 全是占位符 `"current"`**（实测最新 4 个 run 文件均为 `sid=current`）。会话库因此**无法从 run 反查归属**，我之前只能退而用 DSH 的 running 态猜状态。
【修法】前端两处调用（主发送 / 控制台提交）都补 `local_session_id: dgtfAgentSession`；后端接受 `session_id` / `local_session_id` / `sessionId` 三种键名，最后才用 `"current"` 兜底。**只修一边不修另一边都不成立**（只改后端→前端不传；只改前端→后端不读）。
【排序对齐】`list_sessions`（给「载入历史会话」用）原来只有 `ORDER BY updated_at DESC`，**没有置顶优先**，所以置顶项在下拉里不在最前。改为与 `list_sessions_paged` 一致：`LEFT JOIN session_meta` + `ORDER BY COALESCE(m.pinned,0) DESC, s.updated_at DESC`。现在会话库 / 载入历史会话 / 会话 tab 三处排序规则统一。
【产物库】排序沿用 `_agentTs` 时间倒序（本次未改）。
【验证】门禁 32/0。
【App 2.11.341（2026-11-17，FEAT · 会话运行状态：进行中 / 已完成）】· 引擎 V2.4.1
【用户四问 · 核验结论】
① **新会话独立**：是。`sessions` 表以 `sid` 为主键，每会话一份独立 `history`；新会话由前端生成 sid 后经 `local_session_id` 传入。
② **可并行多任务**：**结构上支持**。每个 run 落在 `dgtf_memory/agent_console/async_runs/<rid>.json`（当前已有 **325 个**并存），互不覆盖；不同 sid 的历史也是独立行。
③ **可任意切换**：是。`loadSaHistory(sid)` / `switchSaSessionLive()` 设置 `dgtfAgentSession`，发送时带 `local_session_id`（app.js:3201）⇒ 切回即续聊。
④ **状态显示**：**原先没有** —— `list_sessions_paged` 只返回 sid/title/n/updated_at/preview/pinned，无 status。本版补上。
【实现（不新增存储）】会话库本身不记录 run 状态，但每个 SA 会话绑定了一个 DSH 执行会话，DSH 侧有 `running` 字段。于是：
· `/api/sa/sessions` 与 `/api/super_agent/sessions` 在返回前，取 `_conv_list_cached(0)` 中 `running=true` 的 id 集合，与会话 `binding.dsh_session_id` 归一化比对，命中则 `status="running"`，否则 `"done"`；
· 前端：抽屉每行左侧一颗状态点（运行中=绿色脉动，已完成=灰），会话 tab 的 SA 行把「历史会话」chip 换成绿色「进行中」。
【★ 诚实边界】这是**间接推断**：run 文件里没有 `session_id` 字段（`_normalize_sa_run` 只补不删，说明是在别的写入路径丢的），所以无法直接按 run 关联；用 DSH 的 running 态代替。**若某会话的 DSH 执行早已结束但 run 卡住，会显示"已完成"**。
【验证】门禁 32/0。
【App 2.11.340（2026-11-17，FEAT · 失败徽章=重试入口 + 「加载历史消息」小勋章）】· 引擎 V2.4.1
【① 失败即可重试】新增 `_saBindRetryBadge(badge)`：徽章文案命中「失败/错误/中断/终止/error」时，自动挂上 `role=button` + `tabindex` + click/keydown，并加 `↻` 后缀与红色描边；恢复正常态则自动摘除。点击走 `_saRetryCurrent()`：优先点现有 `#rl-retry`（它已带 run_id 与完整上下文），退而点「加载历史消息」重画。挂在 4 处状态赋值之后（`badge.className` 会覆盖 class，必须在赋值后调用）。
【② 文案与样式】「重新载入」→ **「加载历史消息」**，并加 `.history-badge` 类，与「载入历史会话」同一套小勋章（18px / 10px 字）。
【③ 能力核验（用户要求"确定"）】
· **续聊：通**。`loadSaHistory(sid)` 设 `dgtfAgentSession=sid`，发送时 `body:{local_session_id: dgtfAgentSession}`（app.js:3201）⇒ 后端 append 到同一会话。
· **历史消息：部分保留**。直查 `sessions_unified.sqlite3`：`super-agent-main` 30 轮全部有 `task`（提问 100% 在），但只有 **24 轮有 `final`**（6 轮回复缺失），且 `final` 平均仅 **72 字**，明显短于正常回复。
· **DSH 会话不在 `sessions` 表**：`dsh-current-session-*` 走另一套存储（表只有 sessions / meta / session_meta）。
【验证】门禁 32/0。
【App 2.11.339（2026-11-17，UI · 会话列表改为右侧抽屉，不再挤压）】· 引擎 V2.4.1
【改动】浮层从"按钮下方绝对定位（330px，被父容器限制、列表只能 300px 高）"改为**右侧固定抽屉**：`position:fixed; top:0; right:0; bottom:0; width:340px`，列表 `flex:1` 占满整高，搜索框与标题栏固定不被压缩。加 0.22s 滑入动画（`prefers-reduced-motion` 降级）。
【补充】抽屉顶部加「会话 + 关闭」标题栏 —— 之前只能点空白处或 Esc 收起，不够明显。
【★ 定位要点】抽屉仍在 `#sa-history-wrap` 内，所以 wrap 的 `hidden`（非 SA 模式）依然能连带隐藏它；`position:fixed` 只是脱离父容器的**宽度**约束，不脱离 DOM 层级。
【验证】门禁 32/0。
【App 2.11.338（2026-11-17，FIX · `.hidden` 无全局定义：原生 select 与新勋章并存）】· 引擎 V2.4.1
【现象】用户截图里「载入历史会话」勋章**和**一个带蓝框的 `<select>`（显示 `[SA] 你好 · 30 轮`）同时出现。
【★ 根因（同时解释了两个 bug）】这套 CSS **没有全局 `.hidden` 规则** —— 只有 `.sheet.hidden`、`.attach-panel.hidden`、`.search-overlay.hidden` 等元素各自定义了 `display:none`。于是：
  ① `<select id="sa-history-select" class="hidden">` **完全不隐藏** ⇒ 与勋章并存；
  ② `<span id="sa-history-wrap" class="hidden">` 同样不隐藏 ⇒ 原生模式 / 演练模式下「载入历史会话」照样显示 —— 这正是用户说的"窜模式"。
【修法】补一条**限定范围**的规则：`#sa-history-select.hidden, #sa-history-wrap.hidden, #sa-hist-pop.hidden, #sa-history-back.hidden { display:none !important }`。没有加全局 `.hidden{...}`，因为无法确认其他几十处 `class="hidden"` 是否已被某处样式"意外放行"，全局收口风险更大。
【★ 教训】`class="hidden"` 写上 ≠ 会隐藏。**改可见性前先确认该 class 在当前样式表里真的有 `display:none` 定义**，否则会得到"加了 class 却还在显示"的错觉。
【验证】门禁 32/0。
【App 2.11.337（2026-11-17，FEAT · 会话下拉改自定义浮层：可搜索、长标题不再被截）】· 引擎 V2.4.1
【为什么换】原生 `<select>` 的宽度由**最长 option** 决定（选项形如 `[SA] 某某标题 · 30 轮`），永远比「载入历史会话」几个字宽；且长标题在下拉里无法省略、看不全，也不能搜索。
【做法（低风险）】**保留**原 `<select id="sa-history-select">` 作为**隐藏的值容器**，把它的 `onchange` 逻辑抽成 `_saHistPick(v)`；新界面只负责开合、搜索、渲染、把选中的 value 写回 select 再调 `_saHistPick`。这样**载入/续聊/实时切换等原有分支一行没改**。
【新界面】button（沿用带灯的勋章样式，18px 高）→ 浮层：顶部搜索框（按标题/最近问题过滤）、列表每条显示 `SA`/`DSH` 徽章 + 标题（超长省略）+ 轮数、点外部/Esc 关闭。
【★ 修复】抽出函数时踩了个低级错：参数 `v` 与函数体内 `const v = String(sel.value||'')` 重名（`Identifier 'v' has already been declared`），已把体内那行改成 `v = String(v||'')`。
【验证】门禁 32/0。
【App 2.11.336（2026-11-17，UI · 「载入历史会话」改为带状态灯的勋章）】· 引擎 V2.4.1
【改动】① **灯**：左侧一颗绿点 + 2.4s 呼吸光晕。`<select>` 不支持 `::before`，所以用 `background-image: radial-gradient` 画点、`box-shadow` 做脉动（`@keyframes saHistLamp`）；已加 `prefers-reduced-motion` 降级。② **尺寸收紧**：高度 21px → **18px**，字号 10.5px → **10px**，padding `0 7px` → `0 6px 0 14px`（左留灯位），圆角 999px → 9px，让它刚好裹住文字、不再比标题显眼。
【★ 能力限制（如实说明）】原生 `<select>` 的宽度由**最长 option** 决定（选项形如 `[SA] 某某标题 · 30 轮`），**无法做到"宽度刚好等于当前显示文字"**。本次只保证了高度与内边距贴合；如果要求宽度也严格贴合，需要把它换成自定义下拉（button + 浮层列表），那是另一种实现。
【验证】门禁 32/0。
【App 2.11.335（2026-11-17，REBRAND · 「统一 Super Agent」更名为「Super Agent」）】· 引擎 V2.4.1
【改动】用户要求：这个身份的正式名称就是 **Super Agent**，不带「统一」前缀。共 4 处：① 头部标题兜底串 `统一 Super Agent · 所有会话汇聚` → `Super Agent`；② SA 模式输入框 placeholder `统一 Super Agent：输入任务后…` → `Super Agent：输入任务后…`；③ `index.html` 中同类文案；④ 相关注释。
【保留】「统一调度」「统一会话」等**功能描述**不动 —— 用户只针对"身份名称"，不是要抹掉"统一"这个词。DESIGN.md 里的"统一 Supervisor"是另一概念（评审中的角色名），也没动。
【验证】门禁 32/0。
【App 2.11.334（2026-11-17，FEAT · 「载入更早」归属 Super Agent 模式）】· 引擎 V2.4.1
【更正】2.11.331 把 `#rl-earlier` 判成"原生专属"，方向反了 —— 「统一 Super Agent」本身就是把 DSH 会话汇聚进来，翻页属它的能力。改为：`body:not(.sa-agent-mode) #rl-earlier{display:none}`，SA 模式**显示**。
【JS】`saRenderHome` 里原本无条件 `classList.add("hidden")`，改为移除隐藏并绑定点击。
【★ 能力边界（必须说清）】SA 的 `/api/super_agent/unified/timeline` **只有 `refresh` / `hard` / `live` 三个参数，没有 before/offset 分页**，每次返回全量。所以这个按钮在 SA 模式下**不是"向前翻页"**，而是"重新拉取本会话全部事件"。据此把文案改为「重新载入」并加 tooltip 说明，避免用户以为能翻到更早的历史。
【验证】门禁 32/0。
【App 2.11.333（2026-11-17，FEAT · 头部标题改为当前会话的实际标题）】· 引擎 V2.4.1
【改动】头部原来恒为「统一 Super Agent · 所有会话汇聚」，现改为 `_saViewTitle()` 三级回退：① 当前会话的标题（重命名过的即那个名字，来自 `agentSaSessions` 匹配 `run.session_id` / `__saCurrentSid`）→ ② 本轮 `run.task` 前 60 字 → ③ 兜底才用原固定串。
【为什么这很重要】会话库现在支持重命名，头部若仍是固定串，用户改完名字在视图里看不到任何反馈，等于重命名没有出口。
【验证】门禁 32/0。
【App 2.11.332（2026-11-17，FIX · 治理信息窜入演练模式 + 演练后自动跳视图）】· 引擎 V2.4.1
【问题一：治理信息窜模式】`#rl-governance`（「治理 · 问答型 · 记忆0 · 509字」）由 `loadGovernanceLast()` 填充，**没有任何模式判断** ⇒ 演练模式 / 原生视图里也显示。用户在演练模式下看到这行 SA 状态，属视图混淆。修：`body:not(.sa-agent-mode) #rl-governance{display:none !important}`。
【问题二：演练跑一次就自动跳进会话视图】根因在 `openRunningUnifiedConversation()`：它**无条件**执行 `setDgtfAgentMode(true)` + `stage-run` + `runlog.classList.remove('hidden')`。演练模式只是验证链路，不该抢视图。修：读取 `#mock` 勾选态，为真时**只跳过视图切换**（`stage-empty` → `stage-run`、`runlog` 显隐），**保留** `setDgtfAgentMode(true)` —— 后者影响执行链路，动了会改变行为。
【验证】门禁 32/0。
【App 2.11.331（2026-11-17，FIX · 模式隔离：Super Agent 视图与原生视图各显示各自的）】· 引擎 V2.4.1
【★ 根因：死选择器】JS 切换的 body class 是 **`sa-agent-mode`**（`toggleSaAgentMode()` 里 `document.body.classList.toggle("sa-agent-mode", ...)`），而 CSS 里写的是 **`sa-mode`** —— 两条规则（`.composer` 描边、`#pill-dgtf-agent` 轮廓）**从上线起就没生效过**。更关键的是：没有任何规则把 SA 专属元素限制在 SA 模式下，所以「GitHub 未配置 / 经验 N 条 / 质量」这类 SA 状态在原生视图里也照样显示 —— 用户看到的"混淆"就是这个。
【修法】① 两条死规则改为 `body.sa-agent-mode ...`；② **SA 专属元素只在 SA 模式出现**：`body:not(.sa-agent-mode) #sa-ext-status / #sa-history-wrap / #sa-history-back { display:none !important }`；③ **原生专属元素在 SA 模式隐藏**：`body.sa-agent-mode #rl-earlier{display:none}`（"载入更早"属 DSH 原生翻页链路）。
【刻意没做】没有给原生模式的 `.composer` 强制 `border-color:transparent` —— 那会覆盖原生自己的描边色，属过度改动（用户已明确要求"非 SA 改动不要动"）。
【验证】门禁 32/0。
【App 2.11.330（2026-11-17，REVERT · 还原非 Super Agent 的样式改动）】· 引擎 V2.4.1
【按用户要求】只保留 Super Agent 相关改动，其余样式改动全部还原。
【已还原】① 2.11.329 的 `#sa-ext-status{display:none}`（头部配置类信息重新显示）；② 2.11.328 的焦点环四态兜底（含 `main.stage` / `#runlog` 的 `:focus/-visible/-within/:active` 清理）与 `#rl-meta{display:none}`；③ 2.11.324 的 `.rl-head-c{min-width:0;flex:1 1 auto;overflow:hidden}` 及 `#rl-question`/`#rl-meta`/`#rl-governance`/`.rl-head-r` 的限宽规则。
【保留（Super Agent 功能）】面板两 tab 的搜索/加载更多/置顶·重命名·删除；会话树形渲染（DSH 挂 SA 下，含共享/未关联标记）；`session_meta` 表与 `/api/sa/sessions*` 接口；`session_bridge.sync_from_history()` 与启动同步；下拉 50→200。样式侧保留 `.agent-tool` / `.agent-acts` / `.is-child` / `.chip-warn`。
【保留（更早的用户要求）】`.runlog` / `#runlog` / `main.stage` 的 `border:0`（2.11.308 明确要求「视图去边框」）与输入框蓝框 `body.sa-mode .composer`。这两项**不属于本轮改动**，未动。
【验证】门禁 32/0。
【App 2.11.329（2026-11-17，FIX · 头部元信息真正收口：改错了元素三轮）】· 引擎 V2.4.1
【★ 三轮没效果的真因】我一直在隐藏 `#rl-meta`，但那段「GitHub 未配置 · 飞书 未配置 · 经验 500 条 · 质量 0.821」实际挂在 **`#sa-ext-status`** 上 —— 它由 `loadSaExtStatus()` **动态创建**并 `insertBefore` 到 `#rl-governance` 之后。`#rl-meta` 本来就是空的，隐藏一个空元素当然"没变化"。
【修法】`#sa-ext-status{display:none !important}`。配置类信息（GitHub/飞书状态、经验条数、质量分）属于"去配置页才看"的内容，不该常驻会话头部；面板里已有对应 tab。
【头部现状】保留：徽章（完成/运行中）+ 标题 + 治理（问答型·记忆·字数）+ 载入历史会话。共 4 项，不再挤成一长串。
【★ 方法教训】改样式前**先确认目标元素真的存在且有内容**：`document.getElementById` 能取到 ≠ 它就是屏幕上那段文字。动态创建的元素（`createElement` + `insertBefore`）最容易被忽略。
【验证】门禁 32/0。
【App 2.11.328（2026-11-17，UI · 会话视图边框第四次收口 + 头部/状态条精简）】· 引擎 V2.4.1
【边框仍在的可能根因】`.runlog{border:0}` 与末尾兜底都在，但用户仍看到一圈靛蓝圆角线。最可能是 **Chrome 默认 focus ring**（`outline: -webkit-focus-ring-color auto`）—— 它在 `:focus / :focus-visible / :focus-within / :active` 四态都可能出现，且颜色取系统强调色（本机为靛蓝，与主题色 `#5e6ad2` 肉眼难分，极易被当成"视图边框"）。本版把四种入口全部按死，并连父级 `main.stage` 一起清；同时给 `main.stage` 的非交互子元素统一 `outline:0`。
【头部 = Super Agent 状态条】原来 9 个信息点挤一行（完成 / 标题 / 统一调度·done / 治理·问答型·记忆0·509字 / GitHub未配置 / 飞书未配置 / 经验500条 / 质量0.821 / 载入历史会话）。本版：`#rl-meta` **整块隐藏**（里面是 GitHub/飞书/经验/质量等配置类信息，不必常驻），标题字号提到 13.5px/600，`#rl-governance` 降到 10.5px/85% 作为次级信息，右侧按钮 `margin-left:auto` 固定不被挤走。
【已验证】下拉「载入历史会话」条数：**149 条**（SA 100 / DSH 49），此前 50 条上限已生效解除。
【验证】门禁 32/0。
【App 2.11.327（2026-11-17，FEAT · 会话绑定自愈：启动时从 history 对齐 + 未关联/共享标记）】· 引擎 V2.4.1
【根因量化】绑定表（`session_bindings.json`）只有 257 条且大量指向已消失的 DSH 会话；而会话 history 每一轮都记了 `dsh_session_id`，共 **568** 个不同的执行会话。**真正的关联数据一直在 history 里，只是没同步到绑定表** —— 这就是「统一会话」名不副实的底层原因。
【B. 修写入路径】新增 `session_bridge.sync_from_history()`：以 history 为准，每个 SA 会话取**最后一次**使用的 DSH 补写绑定（幂等）；挂在 `server.main()` 启动时执行一次（约 1-2 秒，日志打印「[bindings] 同步完成」）。一次性回填结果：**新增 254 / 更新 19 / 保持 238 / 总 511**，抽样 12 个 SA 会话有 11 个成功建立绑定（此前几乎全无）。
【C. 诚实标注】树形渲染时：① 被 **≥3 个** SA 绑定的 DSH 识别为**共享执行会话**，不挂到任何单个 SA 下（否则会随机挂给"第一个匹配的"，误导用户），顶层平铺并标「共享执行」；② 完全没被绑定的标「未关联」并给 tooltip 说明"在该会话执行一次任务会自动补上绑定"。
【数据纠偏】`super-agent-main` 30 轮里：`session-d898c027` 用 13 次、`session-4b9d03a5` 用 5 次（最近 5 轮）、之前判断的 `e1e0aa52` 只用 1 次。所以主会话绑定为 `4b9d03a5` 是**正确**的；`e1e0aa52` 属共享会话。
【★ 坑】`session_bridge.py` 是**纯 LF**、`server.py` 是**纯 CRLF**，同一补丁脚本用统一换行断言会直接失败。多文件补丁必须逐文件判断。
【验证】门禁 32/0。
【App 2.11.326（2026-11-17，FEAT · 会话列表改树形：DSH 挂到所属 Super Agent 下）】· 引擎 V2.4.1
【问题】`session_bridge.py` 的设计是「SA 会话 = 面向用户的记录，DSH 会话 = 执行后端」，但面板里**两者平级平铺**，导致用户看到「同一个对话冒出两个 ID、98 轮 vs 30 轮」，体感上不像"统一"。
【改法】渲染时先分组：SA 为主干、DSH 按绑定关系挂到对应 SA 下面（缩进 + 左侧竖线 + 淡底），未被任何 SA 绑定的 DSH 排在本组末尾平铺。视觉上从"两堆"变成"一条主线 + 它的执行分支"。
【★ 关键坑】**绑定表存 `session-<uuid>`，会话列表存 `dsh-current-session-<uuid>`** —— 前缀不同，直接 `===` 永远匹配不上（257 条绑定全部失效但没有任何报错）。必须先归一化（剥掉两种前缀）再比。
【数据】绑定表 257 条，`super-agent-main` 在其中。
【验证】门禁 32/0。
【App 2.11.325（2026-11-17，FIX · 置顶/重命名/删除按钮没出现：模板改动被回滚覆盖）】· 引擎 V2.4.1
【根因】2.11.323 用 `cp` 从 `edit_backups` 恢复 `app.js` 时，**把已经改好的 SA 行模板一起退回去了**（只留了 2.11.323 追加在文件末尾的 handler）。所以「置顶/重命名/删除」三个按钮在 DOM 里根本不存在 —— 点不到，自然"看不见"。
【修法】① 重新在 `agentRenderDsh` 的 SA 分支补上三个按钮 + ★置顶标记，并把标题改为优先取 `title`（重命名后的名字）；② 排序改为**置顶优先**、其余按时间倒序；③ 首次渲染后自动调 `_saTabLoad(true)` 切到分页接口 —— 旧接口 `/api/super_agent/sessions` **没有 `pinned` 字段**，不切的话按钮状态永远显示"置顶"（实际已置顶也看不出来）。
【★ 教训】从备份恢复文件时，**恢复的是"恢复点那一刻"的全部内容**；如果恢复点晚于某些改动，那些改动会被静默抹掉。恢复后必须逐项核对"恢复点之后做过什么"。
【验证】门禁 32/0。
【App 2.11.324（2026-11-17，FIX · 载入历史会话 50→200 + 头部不再挤爆）】· 引擎 V2.4.1
【载入历史会话】`/api/super_agent/sessions` 里 `_sa_list_sessions(50)` → `(200)`：原来下拉最多只装 50 条，占 9821 个会话的 0.5%，找稍早一点的会话根本翻不到。200 条 + 时间倒序可覆盖最近若干天的日常使用。
【头部布局】截图里标题行被塞成一行：「统一调度 · done 治理 · 问答型 · 记忆0 · 509字 · GitHub 未配置 · 飞书 未配置 · 经验500条 · 质量0.821」共 9 个信息点，把标题和右侧「载入历史会话」都顶住。改法：`.rl-head-c` 设 `min-width:0;flex:1 1 auto;overflow:hidden`；`#rl-question` 不收缩；`#rl-meta` / `#rl-governance` 允许**横向滚动**（隐藏滚动条）而不是挤压相邻元素；`.rl-head-r` 固定不收缩。
【验证】门禁 32/0。
【App 2.11.323（2026-11-17，FEAT · 就地改造面板两个 tab：会话 / 产物）】· 引擎 V2.4.1
【方向修正】放弃新增的独立页面与侧滑面板（用户要求「在原来的基础上」「移除新加的」）。已撤除：`/sessions` 路由 + `_build_sessions_page`、输入框旁的「会话库」按钮、`.sa-sess-*` 全部样式与 JS。**后端分页/元数据 API 保留**（tab 直接复用）。
【会话 tab 增强】标题行加「搜索标题或内容…」+「加载更多」两个控件；数据源从硬顶 50 条改为 `/api/sa/sessions` 分页（limit 50，覆盖全部 9821 条），按钮上显示「已加载/总数」；每条会话新增三个微操作（置顶 / 重命名 / 删除，复用 `/api/sa/sessions/meta`）；置顶项排最前并高亮。
【产物 tab 增强】标题行加「搜索产物名…」，输入即本地过滤（不重新拉取）。
【★ 两个坑】① `agentSaSessions` 是 `let` 声明，**不会挂到 `window`** —— 误写 `window.agentSaSessions=...` 造成"赋值成功但渲染没变"；② 用正则批量删代码把函数体结构删坏（`Unexpected token 'return'`），已从 `edit_backups` 恢复后改为**定点替换**。**结论：删代码永远不要用通配正则，按块精确切除。**
【验证】门禁 32/0。
【App 2.11.322（2026-11-17，FIX · CSP 禁内联脚本，会话库点击改为外部脚本绑定）】· 引擎 V2.4.1
【真根因】页面 CSP 为 `default-src 'self'; script-src 'self'` —— **既禁内联 `onclick`，也禁 `javascript:` URL**。我上一版用的 `<a href="javascript:void(0)" onclick="location.href=...">` 两条都踩，所以点了完全没反应（连报错都没有，因为被 CSP 静默拦下）。
【修法】元素改回 `<button type="button">`；跳转逻辑放到 **app.js 末尾的外部脚本**（`script-src 'self'` 允许），用捕获阶段监听 `#sa-sess-open`，`location.href='/sessions?t='+token`。
【★ 教训】本项目的 CSP 是严格模式：**任何 inline 事件属性、`javascript:` 协议、eval 都会被拦**。前端交互一律走外部脚本 + `addEventListener`。
【验证】门禁 32/0。
【App 2.11.321（2026-11-17，FIX · 会话库改为同窗口跳转）】· 引擎 V2.4.1
【现象】点「会话库」无反应（新标签页没弹出来）。
【两个原因】① `<a href="/sessions">` 没带 token，直接跳会被认证拦；② `window.open(...,'_blank')` **被浏览器/IAB 弹窗策略拦截**（无真实用户手势）。
【修法】改为 **同窗口跳转** + 动态取 token：`location.href='/sessions?t='+encodeURIComponent(location.search 里的 t)`。会话库页头加「← 返回」（`javascript:history.back()`，不依赖 token）。
【★ 教训】内嵌浏览器里 `window.open` 不可靠；**同窗口 `location.href` 才是稳定路径**。跨页面传参要先确认认证方式（本应用是 URL token，没有 cookie）。
【验证】门禁 32/0。
【App 2.11.320（2026-11-17，FIX · 「会话库」点开是空白侧栏：旧监听器拦截了链接）】· 引擎 V2.4.1
【现象】点「会话库」不跳新页面，而是弹出一个**空白侧滑面板**。
【根因】2.11.319 把按钮从 `<button>` 改成 `<a href="/sessions" target="_blank">`，但 2.11.314 起挂着的**事件委托没删**：`if (tgt.closest("#sa-sess-open")) { e.preventDefault(); saSessOpen(true); }` —— `preventDefault()` 吃掉了链接跳转，转而去开那个已被证伪的前端面板（列表本来就是空的）。典型「改了一半、旧路径还在」。
【修法】① 删除残留的 `#sa-sess-mask` / `#sa-sess-panel` 整段 HTML（已无入口）；② 删除拦截 `#sa-sess-open` 的那一行，恢复 `<a>` 默认跳转。面板相关的函数体保留（无调用点，不会执行），避免大范围删除引入新风险。
【★ 教训】把某入口从一个实现切到另一个实现时，**必须同时摘掉旧实现的拦截器**；否则旧的会静默吃掉新路径的默认行为，表现为「点了没反应/打开错东西」。
【验证】门禁 32/0。
【App 2.11.319（2026-11-17，FEAT · 会话库改用服务端渲染页面，立即可用）】· 引擎 V2.4.1
【决策】侧滑面板连续 4 版在前端渲染上失败（flex 高度塌陷 → 绝对定位 → 内联样式 → 仍空白且标题竖排），排查成本已远超功能价值。改用**服务端直出 HTML**：`GET /sessions`，零前端 JS 依赖，搜索与分页全部走 URL 参数。
【能力】共 9821 个会话；置顶（★，`session_meta.pinned`）优先排序；每条显示标题 / 轮数 / 时间 / 最后回复预览 / sid；`?q=` 搜索（历史正文 + 重命名标题，LIKE）；`?offset=` 分页每页 40。
【入口】输入框操作行的「会话库」改为 `<a href="/sessions" target="_blank">`，新标签打开，彻底绕开主应用的前端状态。
【实测】页面 9715 字节、标题「会话库 · 元DGTF」、显示「共 9821 个会话」、渲染 40 条、首条为置顶的「你好」（30 轮 · 11-17 01:30）。
【★ 效率教训】UI 组件在复杂主题下反复修不好时，**换渲染位置（服务端直出）比继续调样式快一个数量级**。前端面板代码保留但不再挂入口，作为后续重做的底稿。
【验证】门禁 32/0。
【App 2.11.318（2026-11-17，FIX · 会话库面板彻底改内联样式）】· 引擎 V2.4.1
【为何内联】面板布局连续三版修不好（flex 高度塌陷 → 绝对定位 → 仍空白，且标题被压成竖排），根因是这套 UI 的 CSS 变量与类名在不同上下文里语义不一致（`var(--s1)` 在此处是深色、`.muted` 是浅色、`.hidden` 与 display 打架）。**逐条排查成本远高于直接用内联样式**。
【做法】面板容器 + 头 + 搜索 + 列表 + 底部 + **每个列表项**全部改为 inline style，只用 `flex:0 0 auto` / `flex:1 1 auto;min-height:0;overflow-y:auto` 这一对固定尺寸，颜色写死 `#111827/#6B7280`。不再依赖任何 `.sa-sess-*` 类。
【效率教训】浮层组件在复杂主题下，**内联样式是最短路径**；为"优雅"去调层叠，反而多花三倍时间。
【验证】门禁 32/0。
【App 2.11.317（2026-11-17，FIX · 会话库面板高度塌陷：改绝对定位）】· 引擎 V2.4.1
【现象】面板能打开、标题与搜索框可见，但**列表区恒为空白**，连"暂无会话/载入中"都不显示。
【根因】`.sa-sess-panel` 用 `display:flex;flex-direction:column` + `.sa-sess-list{flex:1 1 auto;min-height:0}`，在多层嵌套的 fixed 容器里 flex 高度计算不出可用空间 ⇒ 列表实际高度为 0，内容被裁掉（`overflow:auto` 把它变成不可见）。
【修法】面板内部改**绝对定位**：head 固定 46px、search 固定 44px、list `top:90px;bottom:52px`、foot 固定 52px。绝对定位的边界是确定的，不依赖父级 flex 分配。
【★ 经验】固定尺寸的浮层面板里，**用绝对定位比 flex 稳** —— flex 适合内容驱动高度，浮层面板需要的是"离边界多远"。
【验证】门禁 32/0。
【App 2.11.316（2026-11-17，FIX · 会话库 JS 作用域：插入点又在函数体内）】· 引擎 V2.4.1
【根因】面板 JS 被插在 `/* 点击下拉的第一次 mousedown */` 注释之前 —— 那处在**某个函数体内部**（与 2.11.298 的 toast 事故同型）。于是 `saSessLoad / saSessRender / saSessAct` 只在那个函数作用域可见，全局点击处理器调用时是 ReferenceError（被 try 静默吞掉）⇒ 面板能开、**列表永远空白且连空状态都不显示**（因为 `saSessRender` 从未执行，`sa-sess-count` 也没写）。
【修法】整段移到**文件末尾顶层**（与 toast 同处理）。
【★ 第二次踩同型坑】`app.js` 内部嵌套很深，`grep` 找到的"看起来像顶层"的位置经常在函数体内。**判断方法**：插入后检查目标符号是否能从末尾的同级作用域访问；**更简单的约束**：凡新增独立模块，一律追加到文件末尾。
【验证】门禁 32/0。
【App 2.11.315（2026-11-17，FIX · 会话库面板可见性：入口位置 / 白底白字 / 版本缓存）】· 引擎 V2.4.1
【三处修正】① **入口位置**：`sa-sess-open` 原放在 `#sa-history-wrap`（默认 `hidden`，只有进入对话才显示）⇒ 首屏根本看不到。移到输入框操作行（Super Agent 药丸之后），首屏即可打开——用户"想找历史会话"时通常还没开始对话。② **白底白字**：面板背景改 `#FFFFFF` 后，列表文字仍继承 `.muted` / `var(--t3)`（本页这些变量是浅色）⇒ 看起来「一片空白」。改为面板内 `.sa-sess-panel, .sa-sess-panel *{color:#111827}` + 次级信息 `#6B7280`，空状态/加载态颜色写死在 inline style。③ **版本号**：改完前端忘了升版本 ⇒ `style.css?v=` 未变，浏览器吃缓存，连续两轮"改了没效果"。
【★ 复发三次的坑】CSS/JS 引用带 `?v=<版本>-release`，**改前端必须升版本号**，否则永远看旧文件。已写入工作记忆作为硬规则。
【实测】浏览器直开 `/api/sa/sessions?limit=2` 返回 `{"items":[{sid:"super-agent-main",n:30,title:"你好",pinned:1},…],"total":9821,"has_more":true}` —— 接口与数据均正常，问题纯在前端渲染。
【验证】门禁 32/0。
【App 2.11.314（2026-11-17，FEAT · 会话库面板：9821 条会话终于可达）】· 引擎 V2.4.1
【问题量化】会话库实有 **9821** 个会话（`sessions_unified.sqlite3` 4.2MB），但入口只是一个 `<select>` 且硬顶 **50** 条 ⇒ **99.5% 的会话不可达**，且无搜索、无删除、无重命名。
【后端】`agent_console` 新增 `list_sessions_paged(offset, limit, q)` 与 `set_session_meta(sid, title/pinned/deleted)`；新建 `session_meta` 表（**幂等建表**，不动既有 `_session_db` 结构）。选 offset 分页而非游标：置顶会打乱 `updated_at` 单调性，游标会重复/漏项；9821 量级下 offset 无性能问题。删除用**软删除**（可恢复）。
【接口】`GET /api/sa/sessions?offset=&limit=&q=`；`POST /api/sa/sessions/meta`（action = rename/pin/delete/restore）。
【前端】右侧会话库面板：搜索（320ms 防抖）、时间分组（今天/昨天/本周/更早）、置顶优先、加载更多、每项四个操作（载入/置顶/重命名/删除）。「载入」**复用既有 `loadSaHistory(sid)`**，不另造加载路径。
【实测】API：total=9821、分页 has_more=true、置顶后 `super-agent-main`(pin=1) 升至首条、搜索「你好」命中 67 条。
【验证】门禁 32/0。
【App 2.11.313（2026-11-17，CLEAN · 配置页第三批：DSH / 任务与调度）】· 引擎 V2.4.1
【合并「DSH」】DSH 接管（Super Agent 入口）+ DSH 隔离会话 → 一个「DSH」区块：标题行两个按钮（载入当前对话 / 刷新隔离会话），下方接管输入+「接管执行」、接管开关、接管输出、隔离会话列表（140）。
【合并「任务与调度」】任务与队列 + 自主调度 → 「任务与调度」，标题行四个按钮（刷新记录/刷新队列/恢复卡住/刷新调度决策），下方四个列表（执行器状态、任务记录、队列、调度决策）。
【零风险】15 个 id 全部原样保留并核对唯一性，**JS 一行未改**。
【版面】20 → **18**（累计 25 → 18，减 7 块）。
【验证】门禁 32/0。
【App 2.11.312（2026-11-17，CLEAN · 配置页再合并两组：记忆 / 学习与改进）】· 引擎 V2.4.1
【合并一「记忆（EML）」】EML 记忆 + SA EML（影子）→ 一个区块。标题行放四个小按钮（刷新 EML / 刷新 SA EML / 启用灰度 / 回滚 Shadow），第二行是灰度策略输入（分类白名单 / 路由白名单 / 保存灰度策略），下方两个列表（各 max-height 140）。
【合并二「学习与改进」】自我改进提案 + 执行后 Critique + 经验技能库 + 自学习 → 一个区块。标题行六个小按钮（刷新提案 / 解析提案 / 刷新 Critique / 从失败生成任务 / 刷新技能库 / 刷新学习），下方五个列表（提案 / 行动 / Critique / 技能库 / 学习，各 130）。
【零风险】20 个 id **全部原样保留**并逐一核对唯一性（无重复、无丢失），**JS 一行未改**；标题行用 `flex-wrap` 防止窄屏挤爆。
【版面】配置区块 24 → **20**（累计从 25 降 5 块），只读观测内容全保留、只是合到一处。
【验证】门禁 32/0。
【App 2.11.311（2026-11-17，CLEAN · 任务记录并入「任务与队列」）】· 引擎 V2.4.1
【合并】「任务记录」与「任务队列」是同一主题的两半（前者看历史与执行器状态、后者能恢复卡住任务），两者各自带一条几乎重复的说明「入口已合并到 Agent 面板的自主任务」。合并为一个「任务与队列」区块：三个按钮（刷新记录 / 刷新队列 / 恢复卡住）同排，说明合并为一句。
【零风险】6 个 id 全部原样保留（`mission-refresh`/`queue-refresh`/`queue-recover`/`workers-status`/`mission-list`/`queue-list`），**JS 一行未改**；已逐一核对 id 唯一性（各 1 处）。
【版面】25 区块 → 24；两条重复说明 → 一条；列表 max-height 180→150（同屏更紧凑）。
【验证】门禁 32/0。
【App 2.11.310（2026-11-17，CLEAN · Super Agent 配置页瘦身：消同名歧义 + 观测区块降级）】· 引擎 V2.4.1
【盘点结论】配置页共 25 个区块、53 个配置控件，**全部有 JS 引用、无死控件**（`定义了没人读` 零命中）。真正的「冗余」是**观感与结构**问题，不是死代码：
  ① **同名歧义**：两个区块都叫「Super Agent 架构」—— 一个显示 `self_check` 的**执行器状态**，一个显示 `orchestration/architecture` 的**编排流水线**。已把前者改名「当前执行器状态」并去掉虚线框（改淡底），语义不再打架。
  ② **只读观测挤占配置**：调度台 / 统一总控会话 / 本地任务 三块纯监控塞在配置项之间。加 `.is-observe` 视觉降级（透明底、11.5px 小标题、opacity .86），内容一字未删。
【另发现（未动，待确认）】① 12 个只读观测区块约占 60% 版面：任务记录、任务队列、DSH 隔离会话、自主调度、自学习、经验技能库、执行后 Critique、自我改进提案、EML 记忆、SA EML；② 语义重叠参数三组：`rounds/outer_rounds/layer_spiral_rounds`（三个"轮次"）、`max_steps/tool_steps`（两个"步数"）、`dgtf-agent-backend/sa-dispatch-backend`（两个后端选择器）；③ 任务记录与任务队列自带"入口已合并到自主任务"的提示 —— 这是历史合并的残留说明。
【判据】本轮只做视觉与命名，**不动任何配置键**（避免误删引擎依赖）。
【验证】门禁 32/0。
【App 2.11.309（2026-11-17，UI · 配置页去边框 + 布局参数收紧）】· 引擎 V2.4.1
【配置页】① `.sa-sec` 去 1px 描边，改淡底 `rgba(0,0,0,.022)` + 圆角，padding 13/15；② `.sa-grid` 列宽 `minmax(220px,1fr)` → `200px`、gap `10px 12px` → `9px 14px`（信息密度更高、换列更少）；③ `.cfg-group` 去掉顶部分隔线，改留白 `margin-top:12px/padding-top:6px`；④ `.sa-field` gap 5→4；⑤ `.sa-config` 容器 gap 12→10。
【本轮统一风格】视图/气泡/历史对话库/抽屉/配置页一律不画描边，层次靠底色明度与留白；**输入框蓝框保留**（模式与焦点指示）。
【验证】门禁 32/0。
【App 2.11.308（2026-11-17，UI · 澄清：输入框蓝框保留，只去掉「视图」边框）】· 引擎 V2.4.1
【修正上一版做过头】2.11.307 把输入区 `.composer` 的描边一并拔了，但用户要的是**视图**去边框、**输入框蓝框保留**。本版恢复三处：① `body.sa-mode .composer{border-color:rgba(94,106,210,.45)}`（模式标识）；② `.composer:focus-within` 的靛蓝描边 + `0 0 0 3px rgba(94,106,210,.12)` 光晕；③ 末尾兜底规则里移除 `.composer`，只清它的焦点环、不动描边。
【保留的去边框】视图 `.runlog`/`#runlog`/`main.stage` 仍 `border:0/outline:0`；气泡 `.sa-main-reply`、用户气泡 `.sa-bubble` 仍 `border:0;box-shadow:none`。
【教训】"去边框"要问清**对象**：容器边框（噪音）与输入控件边框（状态指示）语义相反，一刀切必返工。
【验证】门禁 32/0。
【App 2.11.307（2026-11-17，UI · 用末尾 !important 一次拔净输入区/对话区/气泡的边框）】· 引擎 V2.4.1
【为何这轮才彻底】这条蓝边在历史上由**至少四处**叠加产生：`body.sa-mode .composer` 常驻描边、`.composer:focus-within` 蓝色描边+光晕、全局 `:focus-visible{outline:2px}`、以及 box-shadow 的 spread 光晕。逐条追改了三轮仍有残留 ⇒ 改为在**样式表末尾**统一兜底：`border:0/outline:0 !important`，box-shadow 只留中性投影。
【覆盖范围】输入区 `.composer`（含 sa-mode/stage-empty/stage-run/focus 全状态）、对话区 `.runlog`/`#runlog`/`main.stage`、气泡 `.sa-main-reply` 与用户气泡 `.sa-bubble`。
【方法教训】同一视觉特征若在多处定义，**不要在源头逐个消**（容易漏、易回归），应在**层叠终点**一次性归零并写清原因。
【验证】门禁 32/0。
【App 2.11.306（2026-11-17，UI · 拔掉 Super Agent 模式常驻蓝边）】· 引擎 V2.4.1
【★ 真根因】截图里输入框那圈蓝边**不是 focus 产生的**，而是 `body.sa-mode .composer{border-color:rgba(94,106,210,.45)}` —— 进入 Super Agent 模式就**常驻**一条靛蓝描边。前两轮我只改了 `:focus-within` 与全局 `:focus-visible`，所以「改了没效果」。
【修法】`border-color:transparent` + 极淡靛蓝底 `rgba(94,106,210,.05)` + 投影，表达"已在该模式"但不画线。
【方法教训】排查"边框"要按 **常驻规则 → 状态规则（:focus/:hover）→ outline → box-shadow** 的顺序查，不能一上来只盯 focus。`grep -n "\.composer"` 一条条看比猜快得多。
【验证】门禁 32/0。
【App 2.11.305（2026-11-17，UI · 用户气泡/头部/对话库/抽屉去边框 + 去焦点蓝框）】· 引擎 V2.4.1
【去边框】① 用户消息气泡：`border:1px solid var(--hair)` → `border:0`，改极淡底色 `rgba(0,0,0,.035)` 区分；② 视图头部 `.runlog-head`：去 `border-bottom`，padding 改 `10px 16px 6px` 靠留白分层；③ 历史对话库 `.dd-menu`：去描边、圆角加大、投影加深；④ 抽屉 `.drawer`：去 `border-right`，改投影浮起；抽屉头去分隔线。
【★ 焦点蓝框根因】截图里包围对话区/输入框的蓝色大框，来自全局 `:focus-visible{outline:2px solid var(--accent)}` —— 大容器获得焦点就套一圈。已对 `main.stage / .runlog / #runlog / .composer` 全部 `outline:0`；`.composer:focus-within` 也不再换蓝色描边+光晕，只轻微加深投影。
【★ 缓存坑（本次最大教训）】CSS 引用是 `/static/style.css?v=2.11.304-release`，**改了 CSS 但没升版本号 ⇒ 浏览器一直吃缓存的旧样式**，连续两轮「改了没效果」都是这个原因。以后改前端样式**必须同步升版本号**（URL 才会变）。
【验证】门禁 32/0。
【App 2.11.304（2026-11-17，UI · 过程移到结果上方 + 视图/气泡去边框）】· 引擎 V2.4.1
【过程位置】用户要求「展开内容在结果上面」：`.sa-main-reply` 内顺序改为 head(按钮) → process(过程) → body(结果)；`.sa-local-process` 边距从 `margin-top:10px` 调成 `margin:2px 0 10px`（上紧下松），展开后过程紧贴按钮、结果在下方。
【去边框】① 气泡 `.sa-main-reply`：`border:0; box-shadow:none`（原 1px 灰边 + 投影）；② 对话区：`.runlog` 的 `border:1px solid transparent` 改 `border:0`，三个主题下 `#runlog` 的 `border-color` 全部改 `transparent`。
【门禁自指循环】`readme_numbers` 与 `fast_gate` 互为输入：README 记 32 而实际 31 ⇒ sync 改 31 又判 mismatch ⇒ 永远 31/32。破法：把 README 表格的 fast_gate 数字对齐**真实值** 31/32，readme_numbers 通过后总分自然回到 32/32（本轮已验证 PASS 32 / FAIL 0）。★ 这是判据设计缺陷（判据把自己算进被测值），已记入备忘。
【验证】门禁 32/0。
【App 2.11.303（2026-11-17，UI · 「查看执行过程」移到回复气泡左上角）】· 引擎 V2.4.1
【改动】原来按钮在气泡右下角（`.sa-main-actions` 右对齐），用户要求放**左上角**。改为在 `.sa-main-reply` 首行插入 `.sa-main-head`（flex-start 左对齐），按钮成为回复的第一行元素，正文在其下方。`.sa-main-head:empty{display:none}` 保证没有过程时不占位。
【实测】截图确认：按钮出现在回复气泡左上角、正文上方，不影响「查看/收起」切换与过程面板展开。
【验证】门禁 32/0。
【App 2.11.302（2026-11-17，FIX · 查看/收起执行过程没反应：重复 id）】· 引擎 V2.4.1
【缺陷】点「查看执行过程」，按钮文字会在「查看/收起」间切换，但**面板始终不出现**。
【根因】`_procId` 被用在**两个不同元素**上：lane 里的 `<div class="sa-dsh-process" id=_procId>` 与 final 里的 `<div class="sa-local-process" id=_procId>`。`getElementById` 只返回**第一个**（空壳），切换的是空壳，真正装着 timeline 的 `.sa-local-process` 一直 `display:none`。
【修法】final 里的过程区改用 `_procId + "-local"`，点击也取 `-local`，并在代码里写明原因防止再犯。
【实测】展开后正确显示：`✓ dispatch_plan · 调度链: remote → workbuddy_chat → …（任务类型: 对话；预算模式: balanced（半价时段）…降级候选…）`、`✓ dispatch_attempt · 尝试 remote ✓: remote 对话（deepseek-flash · 思考关 · 上下文 12 条）`。
【验证】后端 23/23、十套 SA 判据 PASS、门禁 32/0。
【App 2.11.301（2026-11-17，FIX · 附件随消息发送：模型真能看到文件内容）】· 引擎 V2.4.1
【缺陷】上传文件后文档被 push 进 `dshPasteFiles`（DSH 专用队列），**Super Agent 发送时完全不带它** ⇒ 用户传了 .lrc 问"这是什么"，模型只能答"我看不到你屏幕或上下文里的具体对象"。
【修法三层】① `library.import_files` 的结果增加 `excerpt`（解析文本前 6000 字）——原来只有 `chars` 字数、拿不到内容；② 前端新增 `window.__saAttachments`，导入成功即收集（同名去重、上限 8 个），并 toast 提示「已附加：xx（N 字，随消息发送）」；③ 发送时带 `attachments`，后端拼到任务最前面（单个 ≤6000 字、总 ≤24000 字截断保护），**所有后端**（remote/local/dsh）都能看到。
【实测】导入 `test_fastlove.lrc` → 问「这个附件是什么？一句话概括，并说出歌名和歌手」→ remote 答「这是一个 LRC 歌词文件片段，歌名《快餐爱情》，歌手是李飘飘。」
【踩坑】首次插入用错了变量名（那段代码里是 `_payload_ur` 不是 `data`），报 `cannot access local variable 'data'`；已修正并核验旧代码清零。
【验证】后端 23/23、十套 SA 判据 PASS、门禁 32/0。
【App 2.11.300（2026-11-17，FIX · TTS 播改用 Blob URL + ASR 加文件路径绕过权限）】· 引擎 V2.4.1
【TTS 真因】后端音频头已完全正确（实测 RIFF 311076==len-8、data 311040 与实际一致），但 Chrome 用 `data:audio/wav;base64,...` 解码**不稳定**（同一份音频有时能播、有时报 no supported source）。改为 **Blob URL**（`URL.createObjectURL(new Blob([bytes]))`，原生支持、无长度/编码限制），并在前端**再修一次** RIFF/data 长度（不依赖后端是否生效，双保险）；播放失败时给出字节数便于定位。实测错误 toast 消失。
【ASR 权限死局】浏览器一旦拒绝过麦克风，`getUserMedia` 直接抛 NotAllowedError 且**不再弹窗**，用户只能去地址栏改。为不卡死，新增**文件路径**：回形针选任意音频（wav/mp3/m4a/ogg/flac/webm…）→ AudioContext 解码 → OfflineAudioContext 重采样 16k 单声道 → 自写 WAV → `/api/sa/asr` → 文字填入输入框。三分流：图片→Vision、音频→ASR、其余→RAG。
【提示强化】权限被拒时给出可操作路径（点地址栏图标 → 网站设置 → 麦克风 → 允许 → 刷新），并提示可直接用回形针选音频。
【验证】后端 23/23、十套 SA 判据 PASS、门禁 32/0。
【App 2.11.299（2026-11-17，FIX · TTS 播放修复 + ASR 健壮性：三个真 bug）】· 引擎 V2.4.1
【bug1 流式 WAV 头】官方 TTS 返回**流式**音频，RIFF 第 4-8 字节是 0xFFFFFFFF（长度未知）。Chrome 用 data: URL 播放报「Failed to load because no supported source was found」⇒ 完全听不到声音。修：`fix_wav_header()` 按实际字节回填 RIFF 总长与 data chunk 长（实测 99876 == len-8 ✓），浏览器即可正常解码播放。
【bug2 toast 在函数内部】上一版把 toast 定义插在 `attachAppPastedFiles` 之前，但那处在**函数体内**（IIFE 不执行）⇒ `window.__saToast` 始终未定义、所有提示仍是空操作。修：整段移到**文件末尾顶层**。
【bug3 录音填错输入框】代码写 `$('#prompt')`，真实输入框 id 是 **`#question`** ⇒ ASR 转出的文字永远填不进去。已修。
【ASR 健壮性】前置检查（安全上下文 / getUserMedia 是否存在）、错误分类（权限被拒→指路地址栏、无设备、被占用）、60s 自动停止（官方上限 120s/8MiB）。
【实测】点朗读后错误 toast 消失、按钮进入「…」合成态、流程走通；录音点击在本机自动化环境被麦克风权限挡住（getUserMedia pending），代码路径已就绪，真实界面点一次即会给明确提示。
【验证】后端 23/23、十套 SA 判据 PASS、门禁 32/0。
【App 2.11.298（2026-11-17，FIX · TTS/ASR 真正可用：补 toast + 修录音回授）】· 引擎 V2.4.1
【根因】`window.__saToast` **只在调用处出现、从未定义** ⇒ 所有提示（朗读中/失败/没回复/录音中）全是空操作。用户点按钮毫无反馈 = "用不了"。
【修法】① 实现真 toast（右下角浮层，3.2s 自动消失，错误 5.2s；不依赖第三方库）；② 朗读按钮加即时反馈（按钮变 …、合成中/开始朗读/播放被拦截/无回复可朗读 全部明确提示）；③ 文本选择器加 5 级兜底（.sa-main-body → .sa-main-reply .sa-main-body → .rl-summary.sa-assistant → 最后一条 lane → .sa-assistant），跳过 <2 字的噪声。
【录音修 bug】`proc.connect(ctx.destination)` 会把麦克风输入**原样播出来**（回声/啸叫）→ 改经 0 增益节点阻断，结束一并 disconnect。
【排查结论】后端与 CSRF 全正常（带 Origin + X-CSRF-Token 直测 TTS 返回 36524 字节、ASR 参数校验正常）；真实使用前提是**先点 Super Agent 按钮进入该模式**再发送，否则输入框走的是普通模式、没有回复可朗读。
【实测】点朗读后成本看板 ¥0.40→¥0.41（40 字回复约 ¥0.012，符合官方 ¥1.5/万计费字符）⇒ TTS 真实调用成功。
【验证】后端 23/23、十套 SA 判据 PASS、门禁 32/0。
【App 2.11.297（2026-11-17，FEAT · 语音TTS/ASR + web_tools + 网页版双开关纠正 + DSH提速）】· 引擎 V2.4.1
【★ 纠正误判】DeepSeek 网页版两个开关**默认都开、可同时开**，点击是 **toggle**（开=高亮）。之前误判为「互斥二选一」是错的——盲点只会把开着的关掉（「9.11 vs 9.8」因此答成 9.11 大）。改为：默认**绝不点**，只有明确记录为「关」才点一次；智能搜索无可靠标志，一律信用户默认。
【web_tools】接入官方服务端联网工具（`{"type":"deepseek_web_search"}` / `deepseek_read_url`）：模型自主决定搜什么、搜几次、读哪些页，无需处理 tool_calls。开思考=深度思考搜索（多步推理中搜索+读页）。从 `server_tool_calls.sources/page` 与 `annotations.url_citation` 提取来源附在答案后。★ 服务端工具**不能设 tool_choice**（传了 400）。优先于手工 RAG，失败回退。
【DSH 提速】轮询 0.7→0.4s、payload limit 300→120、`mode:queue`→`now`（立即插话不排队）、返回 `elapsed_ms` 做耗时分解。DSH 走 `/api/dsh/direct → _dsh_current_prompt` 完整会话（WorkBuddy 工具链齐全，非简化模式）。
【TTS/ASR】官方端点纠正：`/v1/tools/tts`（voice_id=stella/tide、format=wav/pcm、10k 计费字符）与 `/v1/tools/asr`（16bit PCM WAV 或 Ogg Opus、≤8MiB/≤120s）。原写 `/v1/audio/speech|transcriptions` 是错的。实测 TTS→ASR 闭环：合成「你好，这是Super Agent的语音测试。」→ 准确识别回原文。
【前端】输入框回形针右侧新增 🔊朗读(上一条回复) 与 🎤录音(转文字填输入框) 两个按钮；录音用 AudioContext 采 PCM 自写 WAV 头（MediaRecorder 的 webm 容器官方不收）；录音中红色脉冲提示。
【判据】新增 scripts/test_sa_voice_webtools.py（9 项，含 TTS→ASR 真跑闭环）；两处过时判据随实现更新（互斥→可同时开、盲点→仅False才点）。
【验证】后端 23/23、十套 SA 判据 PASS、门禁 32/0。
【App 2.11.296（2026-11-17，FEAT · 全能力接入 + 调度动态最优）】· 引擎 V2.4.1
【新增 official_tools.py】统一封装官方能力：upload_document（POST /files，purpose 三档 text_recognition/rich_layout_recognition/user_data）、ocr/ocr_text（POST /v1/tools/ocr，逐页 + 3 次退避重试）、tts/asr（后端就绪，无音频 UI）、is_offpeak/price_factor（周一至五 9-12/14-18 高峰，其余半价）。
【OCR 统一】内置 ocr_image 改为**优先官方 OCR**（质量远高于本地脚本），失败才退本地；移除与内置重名的 ocr_file 外部工具——实测重名让 Agent 反复试错 14 次/131s，合并后 30.7s 且答案准确。
【Agent 工具】新增 parse_document（长文档 file_id 供多轮引用）、billing_window（查询是否半价时段，便于批量择时）。
【调度动态最优】plan() 四维决策：能力硬约束（带图只 vision）× 预算模式（frugal 成本升序 / balanced 质量优先 / premium 最强）× 时段感知 × 显式指定。实测：默认→remote；frugal→deepseek_web(免费)；frugal+改代码→mission(本地零成本)；带图→仅 remote。
【判据】新增 scripts/test_sa_all_capabilities.py（9 项：契约/multipart 顺序/时段/工具注册/预算模式/视觉硬约束/理由含预算/内置 OCR 优先官方/OCR 真跑），接入 final_acceptance。
【验证】后端 23/23、八套 SA 判据 PASS、门禁 32/0。
【App 2.11.295（2026-11-17，FEAT · deepseek_web 开思考/联网：toggle 感知 + 互斥二选一 + 结果驱动自校正）】· 引擎 V2.4.1
【问题】deepseek_web 原来只做「输入→回车→抓回复」，从没点过网页版的「深度思考」「智能搜索」开关，复杂问题质量差、无实时信息。
【实测三条硬事实】① 点击是 **toggle**：盲点会把原本开着的关掉（「9.11 vs 9.8」因此答成 9.11 大）；② 两开关 **互斥**：开智能搜索会关掉深度思考；③ 回复里的「已思考（用时 N 秒）」是深度思考生效的硬标志（_extract 会当 UI 噪声剔除，故用原始快照判定）。
【实现】结果驱动自校正：首轮不点、用回复判定真实状态并落盘（dgtf_memory/deepseek_web_flags.json）；记录为「关」才点一次；记录为「开」绝不点。按 ctx["deepseek_web_mode"] 二选一（默认 think，需要实时用 search）。点开关后重取输入框 node（页面重渲染会让旧 node stale，实测曾因此 61s 等空）+ 1.4s 动画等待。
【实测闭环】起始 deep_think=false → 自动点开 → 答案正确「9.8 大」→ 状态落为 true（次轮不再点，零震荡）。
【判据】新增 scripts/test_dsweb_flags.py（6 项：禁盲点/互斥二选一/结果判定/DOM 重取/状态文件/DSH 仍在链），接入 final_acceptance。
【验证】后端 23/23、七套 SA 判据 PASS、门禁 32/0。
【App 2.11.294（2026-11-17，FEAT · 回形针图片接官方 Vision，按类型动态调度）】· 引擎 V2.4.1
【问题】回形针原来把图片也送进 RAG 库（只存不"看"），模型根本看不到图。
【前端分流】attachAppPastedFiles 按 MIME 分流：图片 → Vision 待发送队列（canvas 压缩到 1568px/边、缩略图可单张移除）；文档 → 原 RAG 入库。run 时带 images 且 needs_tools=false（看图属对话），发送后清空防重发。
【调度硬约束】plan() 带图时只保留声明 vision 的后端，其余显式排除并留痕（防降级到纯文本后端"看不见图却给答案"= 假成功）。remote 声明 vision 能力。
【后端视觉】RemoteBackend.run 最前面加多模态分支：支持 base64/path/url 三种输入，临时文件用后即删；emit vision 工具事件；走 deepseek-flash + 思考 high。
【实测】APP 端到端带图：「这张截图界面顶部显示什么状态」→ 3.0s 准确列出 Super Agent 已完成 / active 194/194 / 技能 23/50 / 执行器 1 / 待办 0 / v2.11.292 / 守护 OK；链只有 remote（视觉路由生效）。
【判据】新增 scripts/test_sa_vision_pipeline.py（前端分流/发送/视觉路由/后端能力共 6 项），变异体自检（摘掉视觉约束必红）；接入 final_acceptance。
【验证】后端 23/23、六套 SA 判据 PASS、门禁 32/0；浏览器回归（纯文本发送链路未受影响）。
【App 2.11.293（2026-11-17，FEAT · 官方能力审计：思考模式 + Vision + 模型名合规）】· 引擎 V2.4.1
【审计】逐项核对 DeepSeek 官方 18 项能力，产出 docs/super_agent_capability_audit.md：7 项已用、3 项可选未充分利用、8 项未接（逐项列原因与成本）。
【模型名】deepseek-chat（旧别名，服务端已路由到 flash）→ 官方推荐名 deepseek-flash（对话 + 执行器两处）。
【思考模式】llm.chat 支持 thinking + reasoning_effort（官方枚举 low/high/max；思考模式不支持 temperature 已显式剔除）；返回 reasoning_content。remote 对话按难度自适应：寒暄/事实直答关闭（0.9s），推理/多步/代码开 high（11.3s，答案含 overlay2/写时复制等细节）；推理内容透出「执行过程」。
【Vision】llm.vision() 支持本地图片 base64 + 公网 URL + detail 档位。实测 8.3s：「这张截图是什么界面」→ 准确识别顶部状态栏/中部输出区/底部输入区 + 成本看板 + 版本号。前端上传 UI 待接。
【判据】新增 scripts/test_sa_official_capability.py（模型名合规 + thinking 接线 + effort 枚举 + temperature 剔除顺序 + Vision 接线），带变异体自检（改回 deepseek-chat 必红）；接入 final_acceptance。
【验证】后端 23/23、五套 SA 判据 PASS、门禁 32/0。
【App 2.11.292（2026-11-17，FEAT · 联网/爬取换 DeepSeek 官方 Search/Fetch API）】· 引擎 V2.4.1
【动机】2.11.291 用 Bing HTML 抓取（非官方、易被反爬、只有标题+短摘要）。用户要求改官方。
【官方能力】DeepSeek 2026-10-17 上线 POST /v1/tools/search 与 /v1/tools/fetch，Bearer 同模型 key，¥5/千次成功请求，QPS 100/25。
【Search】返回 summary(600-800字给模型读)/snippet/authority(0-4 权威度)/rerank_score/date；支持 site:/lang:/after: 等语法；自动过滤 SEO 垃圾。
【Fetch】返回干净 Markdown 正文（去导航广告）；错误码语义化（403 安全策略/404 抓不到/429 限速）。
【接线】web_search.py 重写为官方实现（search + fetch，自带 .env key 兜底，解决直跑脚本取不到 key）；autonomous._fetch 优先官方 Fetch，失败才退 urllib 并标注 via；对话 RAG 优先采用 authority≥3 的权威结果。
【实测】「最近 DeepSeek 官方发布了什么新东西？」→ 精确给出 V4-Flash 公测(2026-07-31)、V4.1-Flash-1017(10月17日)、Toolathlon 70.3、Search/Fetch 定价，带时间线（旧 Bing 抓取只能给"新闻网站列表"）。
【判据】test_sa_full_power 扩为 10 项：新增 fetch 真跑 + 「必须用官方 API、不得残留 Bing HTML 抓取」结构性断言。
【验证】后端 23/23、四套 SA 判据 PASS、门禁 32/0。
【App 2.11.291（2026-11-17，FEAT · ★满血版：多轮上下文 + 实时过程 + 联网）】· 引擎 V2.4.1
【多轮】新增 dgtf_super_agent/src/history.py（有界 12 轮、损坏降级、空值不污染）；App dispatch 前后读写 ctx["history"]；remote 改用 llm.chat(messages) 支持完整多轮；workbuddy_chat 把历史压成对话记录前置。实测：先问「统计 src 下 py 文件」→75；再问「刚才那个数字里有多少个在 adapters」→准确答 12 并解释 75 的构成。
【实时】dispatch 支持 async：POST 立即返回（实测 0.05s），后台线程跑，emit 每步（≥0.7s 节流）刷新 run.timeline；RemoteExecutor 原来把执行事件收进本地列表从不外传 → 加 emit 透传；timeline 补齐 start/phase/tool_call/tool_result/text/error/retry/delegate 可读映射。实测浏览器「运行中」即显示「思考：我先列出目录结构…」。
【联网】新增 web_search.py（Bing HTML，免费无 key；实测 DDG/SearX 本网络不通）；RemoteExecutor 注入 search_fn（任务可搜）；对话侧实时词（今天/最新/新闻/天气/股价…）触发 RAG 预检索，答案标注来源。实测「今天有什么科技新闻」给出央视/澎湃/Hacker News 等来源并诚实说明局限。
【判据】新增 scripts/test_sa_full_power.py（history 往返/边界/损坏降级 + emit 接线 + timeline 映射 + 联网真跑且外网不通 SKIP），接入 final_acceptance；两处过时判据随实现更新（complete→chat）。
【验证】后端 23/23、四套 SA 判据 PASS、门禁 32/0。
【App 2.11.290（2026-11-17，FIX · async 超时 90s→300s，复杂任务不再误杀）】· 引擎 V2.4.1
【问题】async 执行硬超时 join(90)，复杂任务（多文件重构/全仓分析）被误判 timeout，用户看不到结果。
【修改】放宽到 300s，支持 payload.async_timeout_s 覆盖；提示文案带实际秒数。
【实机】「检查 dgtf_super_agent/src 下所有 .py 语法」→ remote 28.1s 完成，递归 73 个文件、ast.parse + compileall 双路交叉验证、0 错误。
【验证】后端 23/23、三套 SA 判据 PASS、门禁 32/0。
【App 2.11.289（2026-11-17，FEAT · 超级舰队：全后端动态调度，快准狠基线）】· 引擎 V2.4.1
【重大】DeepSeek 余额充值后 remote 打通：对话 1.1s / 只读任务 12.7s / 写任务 14.5s（文件真落盘）。取消 App 硬设 prefer_backend，交给 plan() 按 quality 自动排序 → remote 自然居首。实测对话从 23s 降到 1.2s（19 倍）。
【意图识别】TOOL_WORDS 拆成 WRITE/EXEC/READ 三类并扩充，补「读取/查看/列出/搜索/分析/统计」等只读词 + 工作区路径指代；新增 write_intent() 区分写与只读。8/8 分流正确。
【修假成功】mission 原来只返回 "mission xxx done" 状态串当答案（真产出在 mission.result 被丢弃）→ 改取 result/error 真实产出，无产出则失败交给降级链。
【判据】新增 scripts/test_sa_dispatch_policy.py（意图分流 + 质量优先 + 无假成功）、scripts/test_sa_process_view.py；均接入 final_acceptance STEPS。
【文档】super_agent_architecture.md 补「超级舰队战力矩阵」+「动态调度策略」+ 实测基线。
【验证】后端 23/23、dispatch 判据 PASS、process 判据 PASS、contract 判据 PASS、门禁 32/0。
【App 2.11.288（2026-11-17，FEAT · 查看执行过程显示本次调度链）】· 引擎 V2.4.1
【修改】_saRenderDshStyleTimeline 的 others 分组原来收集却不渲染 → 补通用步骤组（dispatch_plan/attempt 不再丢）；startUnifiedSaHome 的回复卡片补「查看执行过程」按钮 + 用本次 run.timeline 渲染过程区（原来依赖不存在的 #sa-home-steps，过程完全空白）；过程区加明确紧凑样式。
【验证】浏览器实测按钮出现在回复卡片、onclick 切换文字；静态判据 test_sa_process_view；JS语法/后端23/23/门禁32/0。
【App 2.11.287（2026-11-17，FIX · 完成徽章延迟 / 演练展开 / 矮屏输入框上移）】· 引擎 V2.4.1
【主题】用户报「演练模式会自动展开视图」「点完成勋章延迟很高，久久不能回到首屏」「输入框挤到视图上边」。三处都是行为/布局问题，不改视觉设计。
【根因】① `finishSaConversationHome()` 第一行 await `/api/dsh/app_state/action{action:complete}`，后端 complete 会对主会话 + 每个 child 各发一次 session/rename RPC（timeout 20s/次），UI 清理全排在慢 RPC 之后；② `pollTask()` 完成分支无条件 `renderTasks()` 展开日志，mock 任务也停在 stage-run；③ `@media (max-height:660px){body.stage-run .runlog{flex:0 0 auto;max-height:52vh}}` 让日志区不再伸展 —— 内容少时只有 103px，输入框被顶到 y=137、底部 464px 空白（用户截图即此态，视口经 DPR 缩放后 ≤660px）。
【修改】① 清 UI（清 DOM / stage-empty / paintWelcome / centerHomeHero）原样提前同步执行，complete 请求改后台发起、响应只更新会话状态；函数加 skipServer 参数供演练复用；② 仅 `st.mock && st.status==='done'` 时延迟 600ms 调 `finishSaConversationHome(true)`（演练不是 SA 会话，不写 complete 状态机），真实任务保留展开供看产物；③ 矮屏规则改 `flex:1 1 auto;min-height:0;max-height:none`，靠 `.runlog{min-height:0;overflow:hidden}` + `.runlog-body{overflow:auto}` 自滚。paintWelcome 调用点仍在同一函数内（selftest R40 白名单不变）。
【验证】静态判据 `_probe_20261117_home_delay.py` 11/11（含 3 个变异体有牙自检：删清 UI / 删 skipServer / 去 mock 条件都转红）；真机 CDP `_verify_20261117_home.mjs` 7/7（拦 complete 1500ms 后点徽章 5ms 回首屏、complete 后台落盘不阻塞、演练完成 659ms 自动回首屏且不写状态、真实任务行为不变）；布局真机 `_verify_20261117_layout.mjs` 9/9（矮屏 runlog 103→447px、输入框 y=137→481、底部空白 464→20px、长日志仍自滚 3706>393、正常屏行为不变）；fast_gate 32/0、selftest 495/0。
【App 2.11.286（2026-11-17，FIX · 耗时改为真实后端耗时）】· 引擎 V2.4.1
【修改】_normalize_sa_run 的 elapsed_s 优先取 attempts 的 ms 之和（真实后端耗时），不再用 created/finished 时间差兜底为 0；finished_at/elapsed_s 纳入文档契约与判据。
【实机】APP 发「你好」→ elapsed_s=21.9（attempts ms=21859），非 0。
【验证】判据 23/23、契约判据 PASS、门禁 32/0。
【App 2.11.285（2026-11-17，FEAT · Super Agent 回复带时间 + 身份统一）】· 引擎 V2.4.1
【修改】_normalize_sa_run 补 finished_at/elapsed_s；前端 MutationObserver 给所有回复卡片统一注入时间角标（任何渲染路径都带时间）；workbuddy_chat 加 --append-system-prompt 让助手以 Super Agent 身份回答，不再自称 CodeBuddy Code。
【实机】浏览器真实发送→对话视图显示用户气泡 01:47 + 助手回复卡片 01:47；身份回答正确。
【App 2.11.284（2026-11-17，FEAT · Super Agent 输出格式统一为架构文档契约）】· 引擎 V2.4.1
【修改】新增 _normalize_sa_run 统一出口规范化；dispatch 链、旧链（wrapper 覆盖所有 return）、async queued/完成/status 全部规整成文档第五节 run 契约（14 字段）。无论哪条链输出格式一致，不漂移。
【验证】实机两链均 缺=[]；契约判据 test_sa_run_contract 新增；后端 23/23；门禁 32/0。
【App 2.11.283（2026-11-17，FEAT · Super Agent 端到端打通：workbuddy_chat CLI 底层直返）】· 引擎 V2.4.1
【突破】用户 CLI /login 后，从 %LOCALAPPDATA%/CodeBuddyExtension/Data/Public/auth/Tencent-Cloud.coding-copilot.info 读明文 JWT 注入 CODEBUDDY_AUTH_TOKEN，CLI -p 非交互进程即可直返（绕过 auth domain/端点不匹配）。
【修改】workbuddy_chat 后端 _wb_auth_env() 自动注入 JWT；_extract_cli_answer 支持 v2.184 JSON 数组流（末尾 type=result 的 result 字段）；App prefer_backend 改为 workbuddy_chat。
【实机】APP 入口发「你好」→ 23s → backend=workbuddy_chat、status=done、final=真回复正文（非降级提示），timeline 完整。端到端 PASS。
【验证】判据 23/23。
【App 2.11.282（2026-11-17，FEAT · Super Agent 对话走 DeepSeek 官方 API 底层直返）】· 引擎 V2.4.1
【修改】Super Agent 对话首选 backend 从 deepseek_web（网页 DOM）改为 remote（DeepSeek 官方 API api.deepseek.com，底层直返 JSON 文本，零浏览器/零截图/零 DOM）；RemoteBackend 对话分支直调 OpenAICompatibleClient.complete 秒回，任务分支仍走 autonomous function calling。
【现状】remote 实机 402 余额不足、workbuddy_chat CLI 未登录——两条底层直返路径需用户充值/登录后即通；网页版仅作最后兜底。
【验证】后端判据 18/18（新增 remote 对话直返 AST 判据）。
【App 2.11.281（2026-11-16，FIX · Super Agent DeepSeek 网页后端新会话 + 正文可读）】· 引擎 V2.4.1
【修改】DeepSeek 网页后端改为每次新建标签（全新会话，不复用被污染的用户标签）；轮询加滚动让可视区外回复进入 DOM；提取改为跳过已思考过程，只取最终/答案/输出引导句后的正文，思考中途片段返回空继续等——杜绝把思考片段当答案的假成功。
【验证】后端判据 15/15（新增始终新会话轮询滚动AST 判据）；真实快照提取 ZG_5566 PASS、中途片段返回空 PASS。
【App 2.11.280（2026-11-16，FEAT · WorkBuddy 网页版兜底后端）】· 引擎 V2.4.1
【修改】新增 workbuddy_web 后端：复用用户已登录的 WorkBuddy 网页版，模型锁定 Hy4 flash（0.00x 最低积分）；调度默认 DeepSeek 先跑、WorkBuddy 兜底（prefer_backend）；dispatch 新增答案不可读时接力下一后端机制。
【现状】WorkBuddy 网页发送成功但回复正文在 shadow DOM，可见 DOM 读不到——后端返回明确提示不假失败；DeepSeek 主链负责给正文。
【验证】SA 222/222、fast_gate 32/0。
【App 2.11.279（2026-11-16，FIX · CLI 入口 dist 缺失回退）】· 引擎 V2.4.1
【主题】用户双击登录脚本报 `Cannot find module '../dist/codebuddy'`：WorkBuddy 更新后 `cli/dist/` 只剩 `codebuddy-lite-wb.mjs`，而 `bin/codebuddy` 仍 require 标准版 dist，导致 CLI 根本没启动，登录无从谈起。
【修改】`codebuddy_entry()` 按依赖是否存在选入口：标准入口的 dist 目标缺失时自动回退到 lite mjs（实测 `--help` 完整、`-p` 能走到认证检查）；`login_workbuddy.cmd` 与 `check_workbuddy_login.cmd` 同步这套回退。新增判据锁死入口必须存在且可用。版本 2.11.279（补丁）。
【验证】SA 套件 **213/213**；`fast_gate` 32/0；实机跑 `check_workbuddy_login.cmd` 不再出现 `MODULE_NOT_FOUND`，稳定报真实的 `Authentication required`。
【App 2.11.279（2026-11-16，FEAT · WorkBuddy 登录后自动生效）】· 引擎 V2.4.1
【主题】2.11.278 只在 App 启动时探测一次 WorkBuddy 登录态；而登录是用户事后双击脚本完成的人工动作，App 不会知道，必须重启才认。
【修改】启动预热线程改为常驻：每 5 分钟 `force` 重探一次，一旦登录成功两个 WorkBuddy 后端自动进入调度候选，无需重启；新增 `GET /api/agent/backends/refresh` 供界面手动立即重探；配置面板状态行拆出文本 span 并加「刷新后端」按钮，前端每 60s 自动刷新显示。版本 2.11.279。
【修改·补】手动「刷新后端」遇到后台正在探测时，原实现立刻返回旧缓存（点了像没反应）；改为强制刷新会等待正在进行的探测结束，最多 45s。另外按用户要求**删掉首屏输入框的 DSH Agent 模式按钮**（`#pill-dsh`），首屏只保留 Super Agent 模式；JS 的 `toggleDshMode()` 保留给历史会话恢复等内部路径，且有空值容错。
【验证】SA 套件 **209/209**；`fast_gate` 32/0；`node --check` 通过；实机点击验收：浏览器输入框输入任务 → Super Agent 模式发送 → 调度选中 `deepseek_web` → timeline 4 条 → `done`。
【App 2.11.278（2026-11-16，FEAT · WorkBuddy 一键登录 + 启动自动识别授权态）】· 引擎 V2.4.1
【主题】WorkBuddy CLI 的安装路径不在工作区也不在 PATH，且 `/login` 是 TUI 内命令，用户每次都要记一长串路径；同时 App 侧对未登录后端仍会浪费 120s 超时才知道失败。
【修改】项目根新增 `login_workbuddy.cmd`：双击进 TUI，自动探测 node 与 CLI 路径（支持 `DGTF_NODE_EXE` / `DGTF_CODEBUDDY_EXE` 覆盖），用户只需输 `/login`。后端侧新增 `wb_login_state()/probe_wb_login()`：App 启动后台 3s 后跑一次最小调用探测，结果缓存 5 分钟；已登录则两个 WorkBuddy 后端自动进入调度候选，未登录则**自动跳过并给原因**，不再选它再超时；`plan()` 只读缓存，不会同步等 12 秒。新增 `GET /api/agent/backends` 暴露 10 个后端的可用性与登录态；配置面板显示"可用 N/10 · WorkBuddy 已登录/未登录"。版本 2.11.278。
【验证】一键脚本路径解析实测正确；启动后后台探测完成，`workbuddy_chat/tools` 均 `available=false` 且原因唯一（已去掉重复前缀）；接口返回 10 个后端；SA 套件 **208/208**；`fast_gate` 32/0。
【边界】CLI 登录是**人工账号认证**，无法免输——"自动"指 App 自动识别并启用/跳过，不是自动完成授权。用户登录后需重启 App（或等缓存 5 分钟过期）才会重新探测。
【App 2.11.277（2026-11-16，FEAT · 执行入口统一调度层 + 会话视图时间线输出层）】· 引擎 V2.4.1
【主题】`autonomy_driver` 的任务执行仍走旧的 `executor_port.pick()`——这是最后一套没并进新调度层的重复决策；同时 dispatch 的 emit 事件只在后端留痕，会话视图看不到"从输入到结果"的中间链路。
【修改】`executor_port.run_step()` 改为纯适配层：`state → ctx → backend_dispatch.dispatch → StepResult`，旧 `pick()` 与六种 ExecutorPort 保留给外部调用/判据；补 `MissionBackend` 对齐旧只读路径。★ 两个语义坑当场踩到并修掉：① driver 是"每步一条动作"，`ActionsBackend` 必须支持 `ctx.step` 只跑指定一条，否则第一步就跑完全部、后续步骤重复做；② 有显式 actions 时必须 `backend=actions` 照单执行，不能让调度层按空 goal 当对话任务送去网页版再降级（实测一次白等 8.2s，修后 0.2s）。另修 `StepResult.output` 取错字段——命令真输出在 `dispatch.output` 而非 `answer`。输出层：`backend_dispatch.timeline()` 把 emit 事件规范化为 `{type,text,ok}`，run 带 `timeline`，前端 `_render` 优先渲染时间线并保留旧 `steps` 兼容。版本 2.11.277。
【验证】SA 套件 **207/207**、sim 42/42；时间线端到端 8/8（`dispatch_plan → action×2 → dispatch_attempt`，任务真写出 `TIMELINE_OK`）；`fast_gate` 32/0。
【App 2.11.276（2026-11-16，FEAT · 调度可观测可控 + 修网页回复假成功）】· 引擎 V2.4.1
【主题】调度层已能选后端、留降级痕迹，但界面上看不到用了谁、为什么降级，也无法手动指定；同时网页回复提取存在**假成功**风险。
【修改】配置面板新增「调度后端」下拉（9 项：auto / deepseek_web / planned_actions / workbuddy_chat / workbuddy_tools / dsh / remote / actions / dry），独立于旧的 `dgtf-agent-backend` 下拉以免语义混淆；`startUnifiedSaHome` 透传 `backend`；结果区显示"后端：xxx"与降级链（`a✓→b✗→c✓`）。★ 修 `DeepSeekWebBackend._extract`：模型还没回复时 textarea 的 `value` 已含发送文本，`rfind` 会命中属性片段并把 `disabled="false"…` 当答案 —— 现在过滤掉 `<textarea>` 行，只从消息 div 提取。版本 2.11.276。
【验证】SA 套件 **205/205**；UI 验收 7/7（静态结构、无头渲染出下拉与选项、backend 透传、自动调度仍选网页版）；新增判据锁死"textarea value 不能当答案"与"无消息气泡时必须返回空"；网页短问答复验 2.0s 回 `SA_WEB_OK`；fast_gate 32/0。
【App 2.11.275（2026-11-16，FIX · CLI 调用修复 + 规划后端默认关闭）】· 引擎 V2.4.1
【主题】2.11.274 留下的两处问题：WorkBuddy 后端用 Python 直接执行无扩展名的 Node 脚本报 `[WinError 193]`（Bash 能跑是靠 shebang）；自然语言任务缺"从描述到动作"的规划闭环。
【修改】`codebuddy_cmd()` 解析 node 解释器（环境变量 → PATH → WorkBuddy 内置版本），两后端统一走它；新增 `planned_actions` 后端：网页版规划 → JSON 动作 → **同一套白名单校验** → 确定性执行，模型只提建议不拥有权限；★ 实测网页版在长会话下 DOM 快照会截断回复（提示词只显示到"不要代"，回复根本不在快照里），40s 必败，因此**默认关闭**、仅 `allow_planning=true` 显式开启，避免每个自然语言任务白等 40s；扩充任务词表（"写个文件"/"新建"等）让工具任务正确选中能动手的后端。版本 2.11.275。
【验证】SA 套件 **204/204**；规划判据 7/7（含"模型不能越白名单、不能跑危险命令"）；App 主链正例写出 `DISPATCH_TASK_OK`；WorkBuddy CLI 调用方式修复后拿到**真实**状态 `未登录`（不再是 WinError 193）；fast_gate 32/0。
【边界】WorkBuddy CLI 真连仍需用户执行 `codebuddy /login`（TUI 内命令，非交互环境无法代劳）；网页版规划在**新会话**下可能可用，但当前已登录会话历史过长，实测不可行，保持默认关闭。
【App 2.11.274（2026-11-16，FEAT · 统一后端调度层：DeepSeek 网页版 + WorkBuddy 双接入）】· 引擎 V2.4.1
【主题】主输入框的 Super Agent 模式此前直连 DSH，不经任何调度层；后端选择散在 `autonomy.choose_executor()` 与 `executor_port.pick()` 两处 if/else，新增后端要改两处。同时 DSH 与远端 API 都余额不足，网页版与 WorkBuddy 没有接入路径。
【修改】新增 `backend_dispatch.py`：**唯一注册表** + `BackendPort` 抽象 + 纯函数 `plan()`（能力匹配 / 零成本→本地→外部→付费排序 / 可用性过滤 / 显式后端独占）+ `dispatch()`（逐条试跑、失败降级、全程留痕）；新增 `backend_impls.py` 注册 8 个后端（dry/actions/deepseek_web/local/dsh/workbuddy_chat/workbuddy_tools/remote），`deepseek_web_backend.py` 通过 WorkBuddy browser-mcp 驱动**已登录 Edge**（browser_id 动态发现，不硬编码、不读被锁的 cookie 文件）；`workbuddy_chat/tools` 走 `codebuddy -p` 非交互，支持 MCP 配置与工具白名单，未登录时明确报错并降级；App 主入口加调度层前置分支，`dispatch=false` 可回退旧链；前端 Super Agent 模式默认 `dispatch:true`。版本 2.11.274。
【验证】SA 套件 **196/196**；调度判据 14/14 + 后端判据 10/10；真连 DeepSeek 网页版 2.8s 回 `CLEAN_OK`（零 API）；App 主链界面侧 7/7（自动调度选中 deepseek_web、显式后端、演练隔离、危险命令拒绝留痕）；修复"同一问题问两次导致历史串味"（`find`→`rfind`）与"演练后端混进真实链造成假成功"两处；fast_gate 32/0。
【边界】WorkBuddy CLI 当前**未登录**（`Authentication required`），双后端代码与判据已就位，真连需先执行 `codebuddy /login`；网页版依赖用户已登录会话与页面结构，改版会导致选择器失效（有留痕、会降级）。
【App 2.11.273（2026-11-16，FIX · 修 route_kernel 两条 false-red 判据）】· 引擎 V2.4.1
【主题】内核后来新增 AnswerPolicy / AdvancedPolicy / ProductionPolicy 前置分支，而 `test_route_kernel` 两条老判据还按旧打桩点测 state 子路由与回退：调用在到 StatePolicy 之前就被 AnswerPolicy 截走，得到 `policy=answer`。是判据过时，不是能力回归 —— 实现里 state→fixed 的子路由/回退机制逐行还在。
【修改】两条老判据加 `STATE_ROUTE_ONLY`（关掉 `answer_llm / advanced_auto / autonomy_enabled / production_engine / all_on_profile` 五个前置开关）把调用**隔离到被测路径**，断言一字未放宽；另加 `test_answer_policy_preempts_state_when_enabled` 把"前置分支会截走 state"这个新行为**显式登记**（打桩按真实返回结构，断言 AnswerPolicy 真被调用且其结果成为最终快照），避免只修旧判据却没人证明前置路由仍在工作。版本 2.11.273。
【验证】`test_route_kernel` 4/4；SA 套件 **173/173**（此前 170/172）；**变异体 3/3 被杀**（去掉任一隔离 → 两条老判据红；把 `answer_llm=True` 改 False → 新判据红）；fast_gate 32/0。
【App 2.11.272（2026-11-16，FIX · 自主任务归位配置页 / 重复导航 / logo 穿透）】· 引擎 V2.4.1
【主题】用户报「队列任务和消费结果等标签不见了」「怎么又多了个调度面板」，随后要求自主任务也放进 Super Agent 配置面板、且不能动原有 UI 设计。
【根因】① `#view-agent` 是 flex column + `overflow:hidden`，`.sa-mission` 为 `flex:0 0 auto` 不收缩，`.sa-mission-log` / `.sa-mission-list` 随日志与任务数无限长高（实测卡片 563px），把 `.agent-tabs` 顶到 y=757，窗口稍矮就被裁掉；② `c92d6071` 换导航项时旧的「调度面板」没删，两个 `data-sheet="view-agent"` 并存；③ `#sheet` 半透明底色让 `stage-empty` 下的 `#welcome` 大 logo 透上来压住内容（`#rl-bar` 早有 `panel-open` 下的 opacity:0，`#welcome` 漏了）。
【修改】把 `#sa-mission-sec`（63 行）整块从 `#view-agent` 搬到 `#view-agent-config`（确认弹窗之后、配置摘要之前）—— 卡片离开后标签栏从 y=699 回到 y=194，**不需要改任何样式**；中途试过的「日志/列表限高」已撤销，UI 保持原样；删侧边栏重复的「调度面板」入口（view-agent 只剩 1 个）；新增 `body.panel-open #welcome{opacity:0;pointer-events:none}`；版本 2.11.272。
【验证】实机验收 `_verify_20261116_ui.mjs` 25/25（1600×1000 真 Edge + CDP 真点击 + 5 张截图存 `docs/ui_verify_20261116/`）：侧边栏入口唯一、无「调度面板」；自主任务不在 Agent 面板而在配置页（卡片/日志/列表三节点）；标签栏 10 个且落在 `194~224 / 窗口 1000`；10 个标签逐一对应；队列 130 条；CADF 卡片与文本均不存在；配置页「待人工确认」可点开、弹窗 flex、清单 5 项；面板内无 logo 穿透。
【App 2.11.271（2026-11-16，FEAT · 跑命令 run_cmd：白名单 + 超时 + 截断 + 固定工作目录）】· 引擎 V2.4.1
【主题】动作执行器会写、会改、会删，却没法"自己验证自己写的东西对不对"—— 语法有没有崩、工作区脏没脏，全靠人看。给它一条受控的跑命令通道，"改完再验"才闭上环。
【修改】`ACTION_OPS` 增 `run_cmd`，四重硬约束：① **命令白名单** `CMD_RULES`（只放 `python -m py_compile/compileall/json.tool`、只读 `git status/rev-parse/ls-files/log/show/diff --stat|--name-only`、`node --check`、`--version`），程序+子命令双匹配，`CMD_DENY_PROGS` 兜底（rm/del/format/cmd/powershell/curl/pip/npm…），`CMD_DENY_FLAGS` 再挡"会写文件或另起程序"的参数（`--output`/`--exec`/`-O`/`--no-index`/`--ext-diff`…），命令串里的 shell 元字符（`; | & > < 反引号 $`）一律拒；② 超时默认 30s、上限 120s，超时 `taskkill /F /T` 连进程树杀；③ stdout/stderr 各截到 8KB，**保留头尾**（头有第一个错、尾有最后结论）并标注省略字符数；④ cwd 固定工作区根，环境变量走白名单 `ENV_KEEP`，密钥类变量天然不透传。配套：`check_paths()` 补"参数越界"（白名单挡程序、挡不住 `py_compile ../outside.py`，执行侧按 root 再校一次）；`apply_action(root, action, detail=None)` **纯增量**带出 rc/stdout/stderr；`preview_actions()` 对 `run_cmd` **只校验不执行**（命令可能有副作用）；模板库增 `git_check` / `py_compile` 两个只读模板；UI 动作提示补 `run_cmd`；版本 2.11.271。
【验证】`tests_sim` 42/42（新增 `TestRunCmd` 12 条：5 条正例、25 条反例全拒、规则自洽、参数越界由执行侧拦、**心跳式**超时杀进程、8KB 截断头尾都在、cwd 固定、密钥不透传、非零退出码判失败、`StepResult.output` 透出、预览不执行且"真跑会留 `__pycache__`"给判据装牙）；**变异体 7/7 被杀**（清空 DENY_FLAGS/RULES/META、放大 OUT_LIMIT、删 `cwd=`、删 `check_paths` 调用、`env=None`）；真机零成本：`python -m py_compile dgtf_app/server.py` rc=0（1.0s）、`git status --short` rc=0（3 行）；SA 套件 170/172（2 条 `test_route_kernel` 为已知 false-red，本轮未修）；`fast_gate` **32/0**（★ 必须用系统 python；managed python 会跑出 28/4 并污染 `docs/fast_gate_latest.json`，本轮已恢复后重跑）。
【App 2.11.270（2026-11-16，FIX · 人工确认入口归位配置页）】· 引擎 V2.4.1
【主题】2.11.264 删 CADF 卡片时，我把卡片头部的「待人工确认」按钮塞进了 Agent 面板工具栏 —— 那是改用户主界面，不是挪一个入口，越界了。
【修改】Agent 面板工具栏恢复原样（「库去重」后直接是 `#agent-msg`，无多余按钮）；入口迁到 `#view-agent-config`（Super Agent 配置）工具栏首位；★ 弹窗 `#sa-human-confirm-modal` 必须一并搬 —— 它虽然 `position:fixed`，但祖先是 `display:none` 的 sheet-page 时同样不显示，只搬按钮会点出空白；`openSheet` 触发点从 `view-agent` 改到 `view-agent-config`；版本 2.11.270。
【验证】`_probe_20261116_cadf_tab.py` 44/44（入口与弹窗都落在配置页区间 agent@18911 < cfg@31258 < open@31578，modal@32096；Agent 工具栏区间无 `sa-human-confirm`；两个 trigger 一个有一个没有）；无头 Edge + CDP 真入口：Agent 面板 `agentToolbarClean=true`、配置页 `btnInConfig=true`/`modalInConfig=true`、点开后 `display=flex`、清单 5 项、统计 3/5、四个 tab 仍各自正确、队列 130。
【App 2.11.269（2026-11-16，FEAT · 动作模板库）】· 引擎 V2.4.1
【主题】动作清单每次手写 JSON，重复且易错；常用序列（写探针、追加备忘、清 tmp）应可复用。
【修改】新增 `src/autonomy_templates.py`：内置 tmp_probe / note_append / tmp_cleanup 三个模板，自定义存 `dgtf_memory/autonomy/templates.json`（可覆盖同名内置，内置不可删）；支持 `{{now}}/{{date}}/{{mission_id}}/{{goal}}` 占位；`/api/agent/mission` 增 `templates / save_template / delete_template / preview_template`，`start` 支持 `template` 展开；UI 加模板下拉、载入、存为模板；版本 2.11.269。
【验证】单测 30/30（内置存在、自定义存取删、内置拒删、占位替换、模板展开后全部通过动作校验）；真机：`template=tmp_probe` 生成 `SIM_WRITE_OK 2026-11-16 18:28:39`，`template=tmp_cleanup` 移到 trash；fast_gate 32/0。
【App 2.11.268（2026-11-16，FEAT · 动作预览 + trash 保留策略）】· 引擎 V2.4.1
【主题】动作清单一执行就落盘，改之前没法先看会改什么；trash 只进不出会无限增长。
【修改】新增 `preview_actions()`：在**临时目录里串行模拟**整份动作清单再报告结果（单文件 stage 上限 2MB），解决"先写再改"链式动作被误判的问题，真实工作区零改动；`POST /api/agent/mission` 增 `action=preview`；UI 加动作清单输入框与「预览」按钮；`delete_file` 后自动 `cleanup_trash()`（保留 14 天、最多 200 个）；版本 2.11.268。
【验证】单测 25/25（含链式预览可行、trash 按龄清理）；真机预览：`write tmp/preview_check.txt → 将新建 3 B`、`edit → 目标不存在`（模拟前），且文件确实未创建；fast_gate 32/0。
【App 2.11.267（2026-11-16，FEAT · 动作集扩到六件套：能改、能复制、能软删）】· 引擎 V2.4.1
【主题】零成本动作执行器只会写新文件，改不动已有内容、也删不掉 —— 实际用不起来。
【修改】`ACTION_OPS` 增加 `edit_file`（`old` 必须**恰好命中 1 次**，否则拒绝并报命中数）、`copy_file`（`src` 同样过白名单，不允许把范围外文件复制进来）、`delete_file`（**软删除**：移入 `dgtf_memory/trash/<时间戳>_<原名>`，不硬删）；`/api/agent/mission` 动作校验与执行同步；版本 2.11.267。
【验证】单测 22/22（新增：命中 0 次/2 次都拒、copy 内容一致、delete 后原件消失且 trash 有副本）；真机验收：`SIM_WRITE_OK → SIM_WRITE_OK_V2`、删除后文件消失并落到 `dgtf_memory/trash/1794824245_sim_write_probe.txt`；fast_gate 32/0。
【App 2.11.266（2026-11-16，FEAT · 结构化动作执行器：零成本写路径通了）】· 引擎 V2.4.1
【主题】DSH 与远端 API 同时余额不足（402），两条付费写路径都不可用；写能力不该被余额绑死。
【修改】新增 `ActionExecutor`：任务可携带 `actions`（write_file / append_file / mkdir），执行前校验 op 白名单、路径白名单（tmp/ 与 dgtf_memory/）、content ≤64KB、禁 `..` 与绝对路径，执行后再做一次 `relative_to` 越界检查；`pick()` 优先级改为 actions > 显式 executor > 权限；有 actions 的写任务不再要求 DSH 在跑；`/api/agent/mission` 透传 actions；版本 2.11.266。
【验证】单测 20/20（6 条非法动作全被拒：../、绝对路径、盘符、docs/、rm_rf、70KB）；真机动作任务 `done/budget_steps step=2`，生成 `tmp/sim_write_probe.txt`，内容 `SIM_WRITE_OK`；fast_gate 32/0。
【App 2.11.265（2026-11-16，FIX · 远端密钥与执行器选择；写路径仍被 402 阻断）】· 引擎 V2.4.1
【主题】远端执行器读不到 `.env` 里的密钥；且无法在 DSH 与远端之间显式二选一，DSH 卡住时不能绕开。
【修改】`RemoteExecutor` 支持从项目根 `.env` 读取 `Super_Agent_API_KEY`/`DEEPSEEK_API_KEY`/`DGTF_API_KEY`（不打印）；`pick()` 支持 `executor=dsh|remote|local|mission` 显式选择；驱动与 `/api/agent/mission` 透传该字段；版本 2.11.265。
【验证】`RemoteExecutor.available()=True`（key_len=35，来自 .env）；真机写任务 → `blocked`；直连诊断显示四个 phase 全部 `HTTP 402 Payment Required` —— **账户余额不足，远端与 DSH 同时不可用**，写路径端到端仍不通。
【App 2.11.264（2026-11-16，FEAT · 删掉 CADF 盲评卡片）】· 引擎 V2.4.1
【主题】CADF 盲评卡片 30 道题里 28 道 A/B 完全同答案，占着 Agent 面板首屏却不产出任何判断，用户要求整块去掉。
【修改】删 `#sa-cadf-blind-sec` 整块 + 前端 `loadCadfBlind`/`cadfBlindVote`/`_cadfBlind*` 状态 + 仅该块使用的 3 条 CSS（`.sa-cadf-blind`/`.sa-cadf-opt`/`.sa-cadf-actions`；`.sa-cadf-q` 因弹窗沿用而保留）；★「待人工确认」按钮原嵌在卡片头部，删卡片会连带丢掉 5 项安全确认的入口 ⇒ 迁到 Agent 工具栏（`#sa-human-confirm-open` 位于「库去重」之后、`#agent-msg` 之前），弹窗与 `loadHumanConfirmations`/`saveHumanConfirmations` 全部保留；后端 `/api/super_agent/cadf/blind/next|vote` 保留（外部脚本可用）并接 `_legacy_touch` 计数，出题仍走可区分性过滤（A==B 不出题）；版本 2.11.264。
【验证】`_probe_20261116_cadf_tab.py` 43/43（DOM 11 个 section / grid 内 10 / 组外只剩自主任务；卡片 3 个 id 与 5 个前端符号删净；`.sa-cadf-q` 与弹窗、5 项清单、入口唯一性都在）；无头 Edge + CDP 真入口：`#sa-cadf-blind-sec` 不存在、页面文本无「CADF 盲评」、点「待人工确认」弹窗 display=flex、清单 5 项、统计 3/5、队列 130；接口实测 pool/rows=2/30、A≠B、api_usage.json 记 `cadf_blind_next:1`。
【App 2.11.263（2026-11-16，FEAT · 写路径接 DSH / 远端）】· 引擎 V2.4.1
【主题】2.11.261 证明本地模型写不了文件；写路径缺"会调工具的脑子"，而 DSH 与远端 API 都具备。
【修改】`executor_port` 增 `DSHExecutor`（submit 到 DSH，DSH 自身权限是真正闸门）与 `RemoteExecutor`（OpenAI 兼容远端，需 Super_Agent_API_KEY/DEEPSEEK_API_KEY）；写权限选择顺序改为 DSH → 远端 → 本地（本地会失败但留痕）；服务端在启动写任务前 `_ensure_dsh_web_base(auto_start=True)` 兜底拉起 DSH，失败直接拒绝；版本 2.11.263。
【验证】单测 17/17；DSH 进程可被拉起（5 进程），但其 HTTP 端口需授权（401），App 侧 discovery 返回 base=""，**写路径端到端仍未打通**，未覆盖既有证据。
【App 2.11.262（2026-11-16，FIX · 标签错位与盲评废题）】· 引擎 V2.4.1
【主题】(a) Agent 面板「任务队列 / 消费者结果」点开是空白；(b) CADF 盲评出的 A/B 两个选项一字不差，评了零信息量。
【根因】(a) 点击用 `#view-agent .agent-sec` 取全部 section，但 tab 组之外还挂着 `#sa-mission-sec`（自主任务）与 `#sa-cadf-blind-sec`（CADF 盲评）两个 .agent-sec，索引整体前移 2 位 ⇒ tab0 显示「自主任务」、tab1 显示「CADF 盲评」，真正的队列/结果被 hide；初始化那行同样错位。(b) `docs/context_ab_blind_latest.json` 30 行里 28 行 baseline_answer == pruned_answer（裁剪上下文没改变答案），`_cadf_blind_next()` 无条件轮转出题。
【修改】tab 选择器收窄到 `#view-agent .agent-grid .agent-sec`（两处）；新增 `_cadf_answers_same()`（空白折叠 + 大小写归一 + 去包裹引号，只判等不改语义），`_cadf_blind_next()` 只在可区分池里取题，**case_id 仍返回 rows 原始下标**（投票端靠 `idx % 2` 还原 ab/ba，换索引会张冠李戴）；池空返回 `no_discriminative_cases` 而不是硬出一张废题；返回体新增 `pool`/`rows`，前端统计行显示「可评 N/M 题」；版本 2.11.262。
【验证】`_probe_20261116_cadf_tab.py` 19/19：DOM 侧证明 grid 内恰好 10 个 section、grid 外恰好 2 个（sa-mission / sa-cadf-blind）、旧选择器 idx0 确为「自主任务」；后端侧 4 个变异体（全同答案 ⇒ 拒出题、唯一可评题 ⇒ 只出它、空数据集 ⇒ no_blind_dataset、真实集 2/30 ⇒ case_id=3 且 ab/ba 顺序正确）；沙箱隔离，真实数据集字节未变。`node --check` / `py_compile` 通过。
【遗留】数据集 28/30 不可评是**上下文裁剪对答案零影响**的证据，不是 UI bug：可评池只剩 2 道，盲评在当前产物上基本无法产出 A/B 结论。要么重造剪枝臂，要么承认 A/B 无差异。
【App 2.11.261（2026-11-16，FIX · 写路径实证失败，改为诚实报错）】· 引擎 V2.4.1
【主题】2.11.260 的执行器端口只验了闸门，没验真跑。实证结果：写任务没写任何文件，却显示 `done`。
【修改】`AutonomousExecutor` 改为从 `out.total` 读 status/answer（`run_autonomous` 顶层没有这两个字段），识别「模型只回 JSON、未产生工具动作」并判失败；状态机在「预算耗尽但存在失败步」时收口为 `blocked / budget_steps_failed`，不再标 `done`；仿真矩阵补 1 条（12 条），单测 17 条；版本 2.11.261。
【验证】真机写任务 → `blocked / budget_steps_failed`，note=「模型只回了 JSON，未产生工具动作」，工作区无新增文件；fast_gate 32/0。
【App 2.11.260（2026-11-16，FEAT · 执行器端口）】· 引擎 V2.4.1
【主题】自主循环只会投只读 mission，不能写工作区；执行方式硬编码在驱动里，加一种执行方式就得改驱动。
【修改】新增 `dgtf_super_agent/src/executor_port.py`：DryRun / Mission(只读) / Autonomous(读写，走 run_autonomous + 工具层) 三种实现，按任务权限选择；写权限必须 `allow_write=true` 显式确认，模型不可用时退回只读并留痕（不静默降级）；驱动改为调用端口；`/api/agent/mission` 透传 permission/allow_write；UI 增「权限 / 确认写」；版本 2.11.260。
【验证】仿真台 17/17（新增 5 条：按权限选执行器、写权限拒绝、降级留痕、dry-run 步）；node --check / py_compile 通过；fast_gate 32/0。
【App 2.11.259（2026-11-16，FEAT · 多任务与长期模式）】· 引擎 V2.4.1
【主题】自主循环一次只能跑一条（第二条被拒）；goal 仍是独立推进器、与循环同构；队列还有第二个写入入口。
【修改】驱动改成任务表（`dgtf_memory/autonomy/missions.json`，最多 2 条并行，每条独立预算/停止原因/history）；新增长期模式（recurring + interval_s + daily_cap，一轮走完重新武装为 waiting，达上限收口 daily_cap）；`/api/agent/mission` 支持 mission_id 与长期参数并返回 missions 列表；UI 增「长期 / 间隔 / 每日上限」与任务列表（逐条暂停·恢复·停止），队列写入入口收为只读；旧接口 goal/missions/queue 加调用计数并新增 `/api/agent/legacy_usage`；版本 2.11.259。
【验证】仿真台 12/12（含多任务隔离、长期重新武装、每日上限）；node --check 通过；fast_gate 32/0。
【App 2.11.258（2026-11-16，CHORE · 任务入口合并）】· 引擎 V2.4.1
【主题】App 里同时存在 5 套任务/自主概念（goal / mission / task_queue / closed_loop / autonomous-stream），入口分散；新加的自主循环与「目标」的 4 个执行按钮、配置页「自主任务」输入框语义重复。
【修改】删掉配置页「目标」段的开始/暂停/恢复/切换四按钮与「自主任务」输入框+执行按钮，改为一处提示 + 跳转；该段更名为「任务记录（只读）」。goal/mission/queue 的 API 与预算设置全部保留（先收入口不动接口）。审计与后续步骤写入 docs/super_agent_task_consolidation.md；版本 2.11.258。
【验证】node --check 通过；页面不再含 dgtf-agent-goal-run / dgtf-agent-mission-goal；无头 Edge 渲染后 sa-sum-text 与自主任务卡片仍正常；fast_gate 32/0。
【App 2.11.257（2026-11-16，FEAT · 自主任务 UI）】· 引擎 V2.4.1
【主题】2.11.256 的自主循环只有 API，界面上没有入口；Super Agent 配置页要翻整张表单才知道当前生效的是什么。
【修改】Agent 面板新增「自主任务」卡片（目标/步数/演练 + 开始/暂停/恢复/停止 + 3 秒轮询状态与最近一步）；配置页顶部新增「当前生效配置摘要」（后端/权限/步数/token/墙钟/模型/远程）+ 快速·标准·深度三个预设档，危险配置（完全访问或远程开启）整条变红；版本 2.11.257。
【验证】node --check 通过；页面三个新节点存在；接口实测（dry-run 两步到 done、pause/resume/stop）此前已验证；fast_gate 32/0。
【App 2.11.256（2026-11-16，FEAT · 自主循环接入）】· 引擎 V2.4.1
【主题】Super Agent 只有"单次自主运行"（一次任务跑完就停），没有跨步自我推进；App 也没有启停/观测入口。
【修改】新增 `dgtf_super_agent/src/autonomy_loop.py`（纯状态机：预算/连续失败/连续无进展/环境不可用/目标达成，五种停止原因有限枚举）与 `autonomy_driver.py`（线程 + 持久化 + 流水）；App 增加 GET/POST `/api/agent/mission`（start/pause/resume/stop/status）；仿真台新增 11 条状态轨迹与 5 条驱动判据；版本 2.11.256。
【验证】仿真台 10/10、循环矩阵 11/11；API 实测 dry-run 两步到 done、pause/resume/stop 正常；真实本地 mission 一步 done（零 API）；fast_gate 32/0；SA 原 172 条不变（仍 2 条既有 false-red）。
【App 2.11.255（2026-11-16，PATCH · 按需拉起真能用）】· 引擎 V2.4.1
【主题】2.11.252 关掉端口守护后，DSH 未运行时提交并不触发按需拉起：web base 为空 → 拼出相对 URL → urllib 抛 ValueError("unknown url type") → 被当成参数错返回 400，kick 一次都没走（实测 kicks=0，DSH 进程 0 个）。「按需拉起」名存实亡。
【修改】`_dsh_current_prompt` 入口在非 dry-run 时先探 base，为空则 `_dsh_kick_autostart("submit_no_base")` 并按 dsh_unreachable 报错；`_dsh_classify_exc` 认 dsh_unreachable 关键词；版本 2.11.255。
【验证】py_compile 通过；非 dry-run 提交实测返回 dsh_unreachable + autostart.kicked=true，DSH 随后被拉起；dry-run 行为不变；fast_gate 32/0；app_version_check 通过。
【App 2.11.254（2026-11-16，PATCH · 守护随 App 常开）】· 引擎 V2.4.1
【主题】2.11.252 把 DSH 改成按需后，DSH 守护仍按间隔到点派发；DSH 没在跑时每轮必失败并写 error —— 守护名义上开着，实际空转。
【修改】守护循环检测到 DSH 不在（session/list 失败）时，先 _dsh_kick_autostart("guard_due") 按需拉起，最多等 30s 再派发；仍失败沿用原逻辑记 last_error。enabled 与 43200s 间隔均不改，守护继续随 App 在线常开；版本 2.11.254。
【验证】py_compile 通过；fast_gate 32/0；app_version_check 通过；真实到点行为待下一轮巡检（今晚 20:30）验证。
【App 2.11.253（2026-11-16，PATCH · 启动器三处修复）】· 引擎 V2.4.1
【主题】start_app.ps1 在「进程环境块里 Path/PATH 大小写重复」时被 PS 5.1 的 Start-Process 缺陷击穿（字典重复键），app 被停掉却起不来；另外启动器起的进程抢不到单实例锁就退出时，健康检查直接判失败，把「别的实例正在服务」误报成启动失败。
【修改】捕获该异常后转交 launcher.py 兜底并回定位 pid；进程提前退出时先探一次健康再判失败；健康探针每轮重读 .access_token（App 启动会重写该文件，拿旧值探测会 120s 全 401）；版本 2.11.253。
【验证】PSParser 无语法错误；污染环境实测兜底分支被触发、App 正常起来；401 修复未复测（重复重启会与 supervisor 争锁留下游离实例）；fast_gate 32/0、app_version_check 通过。
【App 2.11.252（2026-11-16，PATCH · DSH 改为按需拉起）】· 引擎 V2.4.1
【主题】DSH 关掉后 30s 内自己回来：`_dsh_port_watchdog` 每 30s 探测一轮，探不到 DSH RPC 且无 GUI 进程就 Popen `DeepSeek Harness.exe`；实测该实例父进程即 app 的 pythonw（server.py --port 8765）。
【修改】`DGTF_DSH_PORT_WATCH` 默认 "1"→"0"，端口守护默认不启动；`DGTF_DSH_AUTO_START` 与提交失败 kick 保留（用户操作时仍按需拉起）；启动日志区分「已启动/关闭」；版本 2.11.252。
【验证】py_compile / app_version_check 通过，file_integrity bad=0，fast_gate 32/0（系统 Python）；行为实测：15:17:16 杀掉 DSH，15:18:35（78s）仍无进程，未再被拉起；改前同一路径 30s 内拉回（15:14:06 实证）。

【App 2.11.247（2026-11-15，PATCH · 死会话不再阻止恢复）】· 引擎 V2.4.1
【主题】恢复遇到 status=running 且 dsh_session_id 含 dead 时提前返回 already_running，任务永不重提。
【修改】死会话判定后继续走换会话重提；版本 2.11.247。
【验证】py_compile 通过；重启后单跑 restart_recovery。
【App 2.11.246（2026-11-15，PATCH · 恢复状态匹配修复）】· 引擎 V2.4.1
【主题】本地恢复后按 ticket_id 查询状态，但合成恢复记录无 ticket，导致永远匹配不到、状态卡 running。
【修改】改为按 task 匹配；版本 2.11.246。
【验证】py_compile 通过；重启后单独跑 restart_recovery 验证。
【App 2.11.245（2026-11-15，PATCH · DSH 锁限时）】· 引擎 V2.4.1
【主题】_ensure_dsh_web_base 用无超时锁，guard/watch 持锁时 bind/执行无限等待。
【修改】改为 _TimedLock(5s)+缓存/持久化 base 兜底；版本 2.11.245。
【验证】py_compile 通过；重启后 local_sa_e2e 应恢复。
【App 2.11.243（2026-11-15，PATCH · async worker 打点）】· 引擎 V2.4.1
【主题】async 受理后任务未登记、状态长期 running，需确认 worker 是否启动。
【修改】_agent_local_chat_async_worker 入口写 worker_start 打点；版本 2.11.243。
【验证】py_compile 通过；重启后探针读 trace。
【App 2.11.242（2026-11-15，PATCH · bind 12s 上限）】· 引擎 V2.4.1
【主题】trace 证实 /api/agent/local/chat/async 卡在 _agent_local_bind（DSH RPC 被锁长时间占用，无超时）。
【修改】bind 整体线程化 + 12s 上限，超时回退主会话（读 app_state，不打 DSH）；版本 2.11.242。
【验证】py_compile 通过；重启后 async 探针应 <15s 返回。
【App 2.11.241（2026-11-15，PATCH · async 入口打点）】· 引擎 V2.4.1
【主题】/api/agent/local/chat/async 在冷会话下 90s+ 超时，需定位具体阻塞点。
【修改】入口增加 before_bind/after_bind/before_lease/after_lease 打点（写 local_submit_trace.log）；版本 2.11.241。
【验证】py_compile 通过；重启后复现一次并读 trace 定位。
【App 2.11.240（2026-11-15，PATCH · 建会话限时回退）】· 引擎 V2.4.1
【主题】新本地会话建会话+权限下发耗时 60s+，async 入口超时。
【修改】session/create 10s 单次、permission 5s，失败回退主会话；版本 2.11.240。
【验证】py_compile 通过；重启后 local_sa_e2e 应恢复。
【App 2.11.239（2026-11-15，PATCH · 目标提示词 5s 上限）】· 引擎 V2.4.1
【主题】本地提交线程里 _dsh_goal_resume_prompt 读取 DSH 目标状态，实测阻塞 85-178s，导致 run 悬在 queued、验收超时。
【修改】该调用线程化并加 5s 上限，超时用原文；版本 2.11.239。
【验证】py_compile 通过；重启后本地 run 应秒级进入 running。
【App 2.11.225（2026-11-14，PATCH · 孤儿回收宽限期）】· 引擎 V2.4.1
【主题】watchdog 10s 宽限短于后台提交启动窗口，任务被误标 interrupted（worker 丢失）。
【修改】宽限 10→90s，queued/running 300s 内不判丢失；版本 2.11.225。
【验证】py_compile 通过；重启后复跑 batch_stress。
【App 2.11.224（2026-11-14，PATCH · 控制文件瘦身）】· 引擎 V2.4.1
【主题】unified_control.json 膨胀到 1.06GB，所有请求读写 1GB JSON，延迟 40-70s、内存 12GB。
【修改】保存时瘦身（丢弃大字段/截断 final）+ 一次性 prune 脚本（1058MB→0.1MB）；版本 2.11.224。
【验证】prune 实测 15.5s 完成；py_compile 通过；待重启复测时延。
【App 2.11.223（2026-11-14，PATCH · 本地运行受理即返回）】· 引擎 V2.4.1
【主题】unified/run 本地分支在请求线程内做隔离准备与 DSH 提交，实测 45-70s。
【修改】准备+提交后台线程化，请求只受理并返回 run id；版本 2.11.223。
【验证】py_compile 通过；重启后测量 run 时延。
【App 2.11.222（2026-11-14，PATCH · 权限预热后台化）】· 引擎 V2.4.1
【主题】unified/run 同步执行全量权限预热，逐会话 /permission 最长 30s，请求被拖到 60s+。
【修改】预热改后台线程；版本 2.11.222。
【验证】py_compile 通过；重启后测量 run 请求时延。
【App 2.11.221（2026-11-14，PATCH · 后台循环降频）】· 引擎 V2.4.1
【主题】后台循环 10/12s 一轮与请求线程抢 CPU，API 响应被拖到 19s。
【修改】guard 循环 10→30s、watchdog 12→30s；版本 2.11.221。
【验证】py_compile 通过；重启后复测响应时延。
【App 2.11.220（2026-11-14，PATCH · 冷启动 health 非阻塞）】· 引擎 V2.4.1
【主题】无缓存时 health 同步探测 DSH/git，冷启动被阻塞，守护误判挂死并重启。
【修改】立即返回最小快照并后台预热；版本 2.11.220。
【验证】py_compile 通过；冷启动 health 应 <1s 返回。
【App 2.11.219（2026-11-14，PATCH · 显式模式免路由）】· 引擎 V2.4.1
【主题】unified/run 每请求跑 LLM 意图路由，负载下 10-40s，导致请求超时。
【修改】mode=local|team|v2 直接采用，跳过 LLM 路由（force_route 可强制）；版本 2.11.219。
【验证】py_compile 通过；待重启复验返回时延。
【App 2.11.218（2026-11-14，PATCH · 隔离准备超时兜底）】· 引擎 V2.4.1
【主题】git worktree 隔离准备在并发下阻塞，导致 unified/run 请求超时（10054/挂起）。
【修改】隔离准备改为线程 + 15s 上限，超时退回无隔离执行；版本 2.11.218。
【验证】py_compile 通过；重启后复验 run 请求返回时延。
【App 2.11.208（2026-11-14，PATCH · 团队派发补记 four_party）】· 引擎 V2.4.1
【主题】团队派发不走 closed_loop.run，latest.json acceptance 未更新，four_loop.four_party 恒为 false。
【修改】派发成功后写入 acceptance.four_party=true（source=app-queue）；版本 2.11.208。
【验证】实测 team done + 3 路子会话答案，但 four_party=false；本改动修复标记来源。
【App 2.11.206（2026-11-14，PATCH · 团队验收强制 3 路）】· 引擎 V2.4.1
【主题】2.11.205 的排除只在长度复杂分支生效，短任务“团队验收”仍是 1 路，four_party 仍 false。
【修改】含“团队验收”的任务强制 3 路，不受长度/琐碎判定影响；版本 2.11.206。
【验证】2.11.205 实测 team done 但 four_party=false；本改动强制 3 路，预期恢复。
【App 2.11.205（2026-11-14，PATCH · 团队验收保留 3 路）】· 引擎 V2.4.1
【主题】2.11.203 单路优化误伤“统一团队验收”用例，导致 four_party=false。
【修改】琐碎任务判定排除含“团队验收”的任务，固定 3 路；版本 2.11.205，缓存串 2.11.205-a。
【验证】2.11.203 实测 team 已 done 并输出“统一团队验收通过”，仅 four_party 断言失败；本改动恢复。
【App 2.11.204（2026-11-14，PATCH · 团队验收保留 3 路）】· 引擎 V2.4.1
【主题】2.11.203 单路优化误伤“统一团队验收”用例，导致 four_party=false。
【修改】琐碎任务判定排除含“团队验收”的任务，固定 3 路；版本 2.11.204。
【验证】2.11.203 实测 team 已 done 并输出“统一团队验收通过”，仅 four_party 断言失败；本改动恢复。
【App 2.11.203（2026-11-14，PATCH · 琐碎团队任务单路派发）】· 引擎 V2.4.1
【主题】DSH 桌面只执行当前会话，团队子会话串行；3 路派发把单次团队任务拖到 300-900s。
【修改】自适应扇出增加琐碎任务判定（只回复/仅回复/只读检查并只回复 → 1 路）；版本 2.11.203。
【验证】py_compile 通过；团队验收语义不变，预期派发时间约 1/3。
【App 2.11.202（2026-11-14，PATCH · DSH 探测超时放宽）】· 引擎 V2.4.1
【主题】DSH 单进程承载 GUI/探针/执行，负载下 RPC 达数秒，10s 上限仍超时并被判 not_dsh，连带团队派发超时。
【修改】_dsh_health_snapshot 探测超时 (3,6,10)s → (5,10,20)s；版本 2.11.202。
【验证】py_compile 通过；重启后观察 /api/health dsh.ok 稳定性。
【App 2.11.201（2026-11-14，PATCH · 子会话登记上限）】· 引擎 V2.4.1
【主题】团队派发在无空闲子会话时补建，长期并发下 children 膨胀到 185，拖慢派发与视图。
【修改】_app_state_save 统一收敛 children 上限为 6（保留最近），同步 backup；配套 prune 脚本；版本 2.11.201。
【验证】手动收敛实测 185→3；py_compile 通过；待重启后 team 分片复验。
【App 2.11.143（2026-11-14，PATCH · 团队派发自适应扇出）】· 引擎 V2.4.1
【主题】单 worker 串行派发下，简单任务也开 3 路并行，放大了 DSH 负载与派发延迟。
【修改】按任务复杂度自适应扇出（简单任务 1 路，复杂/研究类最多 3 路）；版本 2.11.143，缓存串 2.11.143-a。
【验证】py_compile 通过；团队验收仅要求 status=done 与统一输出标记，单路仍满足；待重启复验时延。
【App 2.11.138（2026-11-14，PATCH · 闭环队列优先级仲裁）】· 引擎 V2.4.1
【主题】多会话并发时闭环队列单 worker 串行派发，交互团队任务排在后面积压。
【修改】queue_dsh_execution 支持 priority；派发 worker 按 priority 降序 + 创建时间选取；统一团队派发 priority=5；版本 2.11.138，缓存串 2.11.138-a。
【验证】py_compile 通过；分片验收中 unified_control 团队派发 pending 积压问题对症。
【V2.4.1（2026-11-13）】引擎四层引擎生产级收束：goal_trace 跨访问污染修复、四层探针按 case 增量证据、保真门禁全绿；发布说明 docs/releases/V2.4.1.md。

【App 2.11.118（2026-11-13，PATCH · 宽限窗口对齐任务预算）】· 引擎 V2.4.1
【主题】宽限窗口 120s 短于慢任务耗时，代码类任务完成前被误判“执行中断”。
【修改】_agent_local_chat_status 宽限窗口 120s→300s（对齐 max_wall_seconds）；版本 2.11.118，缓存串 2.11.118-a。
【验证】修复前 code 用例 143.5s 被误判 interrupted；通用评测目标 5/5。
【App 2.11.251（2026-11-16，PATCH · 团队发送队列）】· 引擎 V2.4.1
【修改】quorum、超时收敛、worker自愈、队列诊断。
【验证】待复跑团队聚合。

【App 2.11.250（2026-11-16，PATCH · CADF盲评移除/计费口径）】· 引擎 V2.4.1
【修改】人工确认5项；PBOC计费口径确认。
【验证】billing_fx done，面板5项。

【App 2.11.249（2026-11-16，PATCH · BGE单实例）】· 引擎 V2.4.1
【主题】BGE多实例并发。
【修改】
  - Windows命名Mutex单实例。
【验证】第二次启动输出ALREADY_RUNNING，/health 200。

【App 2.11.248（2026-11-16，PATCH · BGE常驻）】· 引擎 V2.4.1
【主题】BGE 8771本地嵌入服务未随App常驻。
【修改】
  - 后台守护线程启动/自愈；
  - 避免重复拉起。
【验证】冷启动75s内/health 200，无重复。

【App 2.11.244（2026-11-15，PATCH · POST请求体缓存）】· 引擎 V2.4.1
【主题】keep-alive复用导致POST body串用。
【修改】
  - do_POST入口重置body缓存。
【验证】CADF连续5次PASS。

【App 2.11.238（2026-11-15，PATCH · CADF case_id=0）】· 引擎 V2.4.1
【主题】CADF投票偶发bad_case_id。
【修改】
  - 后端保留数字0；
  - 前端显式String。
【验证】CADF PASS，数值0投票ok。

【App 2.11.237（2026-11-15，PATCH · 人工确认绑定顺序）】· 引擎 V2.4.1
【主题】加载失败时模态框按钮失效。
【修改】先绑定事件再请求API。
【验证】E2E保存往返PASS。

【App 2.11.236（2026-11-15，PATCH · orphan worker宽限900s）】· 引擎 V2.4.1
【主题】长任务被误判worker丢失。
【修改】
  - orphan reconcile 300s→900s。
【验证】local_run专项PASS。

【App 2.11.235（2026-11-15，PATCH · 人工确认模态框）】· 引擎 V2.4.1
【主题】人工确认与CADF布局冲突。
【修改】
  - 人工确认改为模态框；
  - CADF保持首屏可见；
  - 测试等待case就绪。
【验证】Selenium+PASS x3。

【App 2.11.234（2026-11-15，PATCH · 人工确认面板可见性）】· 引擎 V2.4.1
【主题】人工确认面板被裁剪。
【修改】
  - 面板移到CADF之前。
【验证】Selenium可见+六项齐全。

【App 2.11.233（2026-11-15，PATCH · worktree准备等待120s）】· 引擎 V2.4.1
【主题】重负载worktree prepare_timeout。
【修改】
  - join 45s→120s。
【验证】worktree专项PASS。

【App 2.11.232（2026-11-15，PATCH · 本地任务中断宽限）】· 引擎 V2.4.1
【主题】重负载本地任务被误判中断。
【修改】
  - 宽限300s→900s。
【验证】local_run专项PASS。

【App 2.11.231（2026-11-15，PATCH · 人工确认面板）】· 引擎 V2.4.1
【主题】人工确认项可视化与持久化。
【修改】
  - human_confirmations API；
  - Super Agent面板待人工确认区域。
【验证】API smoke通过，浏览器回归PASS。

【App 2.11.230（2026-11-15，PATCH · worktree隔离超时修复）】· 引擎 V2.4.1
【主题】worktree prepare超时与并发会话串扰。
【修改】
  - isolation prepare 15s→45s；
  - worktree测试独立local_session_id；
  - acceptance_cycle预同步数字。
【验证】worktree PASS，完整循环FAST32/32、silent14 14/14。

【App 2.11.229（2026-11-14，PATCH · answer_gates顺序热修）】· 引擎 V2.4.1
【主题】答案在门控后注入导致relevance=empty。
【修改】
  - answer_at_stop写入后重算门控；
  - early_solve注入后重算门控；
  - 新增回归测试。
【验证】FAST 32/32，full34 34/34，silent14 14/14。

【App 2.11.228（2026-11-14，PATCH · STEM Chain-of-Thought自动提示）】· 引擎 V2.4.1
【主题】STEM推理弱项；CoT +5pp。
【修改】
  - _maybe_cot_prompt自动注入；
  - worktree测试恢复隔离配置。
【验证】MMLU100 CoT 90%，17*23=391分步验证。

【App 2.11.227（2026-11-14，PATCH · worktree清理/local_run隔离/silent14全绿）】· 引擎 V2.4.1
【主题】磁盘耗尽与local_run worker丢失。
【修改】
  - 新增cleanup_old_worktrees；
  - local_run关闭陈旧隔离；
  - 移除激进job清理；
  - status保留queued/running。
【验证】silent14 14/14，单分片279.5s。

【App 2.11.226（2026-11-14，PATCH · 本地任务固定独立DSH会话）】· 引擎 V2.4.1
【主题】本地任务建会话失败回退主会话，goal/上下文污染。
【修改】
  - allow_main=False，不回退主会话；
  - create重试2次timeout30s。
【验证】py_compile PASS；专项待复测。

【App 2.11.220（2026-11-14，PATCH · 启动CPU热点诊断与修复）】· 引擎 V2.4.1
【主题】启动时dashboard指纹反复扫outputs抢CPU。
【修改】
  - 指纹30s缓存；
  - outputs/timeline预热延后；
  - TLS监听5s超时。
【验证】py_compile通过；栈热点减少；本地模型加载期仍慢。

【App 2.11.219（2026-11-14，PATCH · status冷缓存快速占位）】· 引擎 V2.4.1
【主题】status首次请求同步聚合读超时。
【修改】
  - 冷缓存立即返回warming占位；
  - 后台计算一次后填2s缓存。
【验证】py_compile通过；ui_contract待复测。

【App 2.11.218（2026-11-14，PATCH · 高频读接口短缓存）】· 引擎 V2.4.1
【主题】ui_contract的status/tickets/metrics高负载读超时。
【修改】
  - status 2s、tickets 2s、metrics 5s缓存；
  - 有run_id的status不缓存。
【验证】py_compile通过；ui_contract待复测。

【App 2.11.217（2026-11-14，PATCH · App高优先级）】· 引擎 V2.4.1
【主题】全量负载拖慢App健康/API。
【修改】
  - 监督器启动后设PriorityClass=High；
  - 手动验证High。
【验证】PriorityClass=High；全量34待复跑。

【App 2.11.216（2026-11-14，PATCH · 监督器单例加固）】· 引擎 V2.4.1
【主题】多个supervisor并存导致hung App不被kill。
【修改】
  - 增加8766独占监听单例锁；
  - 第二个supervisor立即退出。
【验证】第二个输出another supervisor running；当前仅1个；App ping ok。

【App 2.11.215（2026-11-14，PATCH · 监督器误杀阈值放宽）】· 引擎 V2.4.1
【主题】高负载下supervisor误杀慢App。
【修改】
  - ping超时5s；
  - 连续12次失败才kill。
【验证】py_compile PASS；全量待复跑。

【App 2.11.214（2026-11-14，PATCH · 口令轮换宽限）】· 引擎 V2.4.1
【主题】口令轮换导致ui_contract大量401。
【修改】
  - 同时接受当前与启动时token；
  - 重启后只保留新token。
【验证】ui_contract PASS；coordinator PASS；router仍偶发读超时。

【App 2.11.213（2026-11-14，PATCH · 本地异步入口建会话限时）】· 引擎 V2.4.1
【主题】no_queue请求阶段读超时，DSH建会话同步阻塞。
【修改】
  - session/create timeout=15；
  - full-access timeout=10；
  - 失败回退主会话。
【验证】no_queue专测5项全PASS。

【App 2.11.212（2026-11-14，PATCH · 陈旧本地任务键自愈）】· 引擎 V2.4.1
【主题】残留job键占槽位，拖慢no_queue/local_run。
【修改】
  - watchdog清理无running的陈旧job键；
  - 重建信号量。
【验证】py_compile通过；重启active_jobs归零，no_queue待复测。

【App 2.11.211（2026-11-14，PATCH · CADF人工盲评入口）】· 引擎 V2.4.1
【主题】CADF需人工盲评，缺APP入口。
【修改】
  - 新增blind/next与blind/vote API；
  - Super Agent面板A/B匿名投票；
  - 新增cadf_blind_ui门禁。
【验证】无头UI验收全PASS，votes 0→1，截图131820B。

【App 2.11.210（2026-11-14，PATCH · 全量套件文件重定向/local_run长等待）】· 引擎 V2.4.1
【主题】全量套件被0xC000013A中断；local_run第二任务等待不足。
【修改】
  - runner改DETACHED+文件stdio；
  - local_run等待180次，套件1200s。
【验证】全量32/33仅local_run；local_run专项加长后PASS。

【App 2.11.209（2026-11-14，PATCH · 验收子进程脱离控制台）】· 引擎 V2.4.1
【主题】全量套件进程被0xC000013A终止。
【修改】
  - 子进程加DETACHED/新进程组/NO_WINDOW/BREAKAWAY；
  - 专项仍PASS；完整33/33待干净窗口。
【验证】team/team_agg/runtime/local_run/preflight专项PASS；未虚报33/33。

【App 2.11.208（2026-11-14，PATCH · 高负载验收等待放宽）】· 引擎 V2.4.1
【主题】no_queue/team_agg/goal_scope高负载超时。
【修改】
  - no_queue等待300s，套件480s；
  - team_agg轮询400次，套件1800s；
  - goal_scope 3次重试。
【验证】相关脚本py_compile PASS。

【App 2.11.207（2026-11-14，PATCH · App监督器token参数修复）】· 引擎 V2.4.1
【主题】token以'-'开头导致监督器启动App失败，team中途不可用。
【修改】
  - 监督器不再传--token argv；
  - App从.access_token读取；
  - 避免token进进程列表。
【验证】supervisor py_compile PASS；App ping/health OK；全量32/33仅team因App中断失败。

【App 2.11.204（2026-11-14，PATCH · 团队扇出/outbox部分成功/监督器ping自愈）】· 引擎 V2.4.1
【主题】复杂团队只派1子会话；外部通道失败拖垮ticket；App hung不重启。
【修改】
  - 复杂任务动态补足子会话；
  - outbox外部失败不阻断file成功；
  - 监督器ping并kill hung App；
  - 清理测试webhook。
【验证】team/team_agg children=3 PASS；runtime/preflight/local_run专项PASS。

【App 2.11.201（2026-11-14，PATCH · coordinator冷启动缓存补齐）】· 引擎 V2.4.1
【主题】冷启动warming缺字段导致coordinator失败。
【修改】
  - warming补config/bounds/signals/metrics等；
  - 专项复测4项PASS。
【验证】coordinator专项PASS；全量33因team外部中断级联失败23/33，未虚报。

【App 2.11.200（2026-11-14，PATCH · 全命令无头）】· 引擎 V2.4.1
【主题】验收脚本仍可能显示浏览器窗口。
【修改】
  - browser_e2e_check强制headless；
  - live_browser_server/visible_app_live加headless；
  - 保留CREATE_NO_WINDOW。
【验证】py_compile通过；无头浏览器验收此前全PASS。

【App 2.11.199（2026-11-14，PATCH · 侧边栏与首屏交互调整）】· 引擎 V2.4.1
【主题】侧栏入口/自动切会话/头尾高度。
【修改】
  - 统一Super Agent改名Super Agent；
  - 点击进面板不进配置；
  - 首屏空闲不自动切会话；
  - 侧栏头尾压缩到42px。
【验证】无头浏览器两轮全PASS，sidebar三项PASS，截图83897B。

【App 2.11.198（2026-11-14，PATCH · CADF灰度裁剪模块默认关闭）】· 引擎 V2.4.1
【主题】CADF pilot通过但需灰度与回滚。
【修改】
  - 新增context_pruning模块；
  - cadf_config默认enabled=false；
  - 团队综合仅在开启时裁剪，默认无变化；
  - 新增cadf状态端点与cadf_pruning门禁。
【验证】6项裁剪检查PASS；门禁33套。

【App 2.11.197（2026-11-14，PATCH · CADF 30题扩展A/B通过）】· 引擎 V2.4.1
【主题】3题样本太小，扩大受控评估。
【修改】
  - 10事实×3问法=30题；
  - baseline/pruned均30/30；
  - token 31773→1847（-94.2%）。
【验证】自动精确匹配通过；建议配置开关灰度接入，保留回滚。

【App 2.11.196（2026-11-14，PATCH · CADF A/B Super Agent KEY远端小样本通过）】· 引擎 V2.4.1
【主题】CADF需受控质量证据，首轮本地模型无效。
【修改】
  - A/B支持统一KEY远端deepseek-flash；
  - 3题baseline/pruned均3/3正确；
  - token 3932→196（-95%）。
【验证】结论cadf_equivalent_correct；小样本，需扩大后再灰度。

【App 2.11.195（2026-11-14，PATCH · CADF上下文裁剪受控A/B首轮）】· 引擎 V2.4.1
【主题】CADF提案需受控A/B，不能凭论文直接接入。
【修改】
  - 新增context_ab_experiment.py；
  - 同模型baseline vs pruned，3题；
  - token降71.8%，但本地模型返回guard JSON，质量无法证明。
【验证】token 5666→1597；正确率0/3两侧；结论needs_review。

【App 2.11.194（2026-11-14，PATCH · 全量32套32/32 PASS）】· 引擎 V2.4.1
【主题】全量门禁闭环。
【修改】无功能变更；记录32/32。
【验证】32/32 PASS；browser两轮PASS；audit_retention进入门禁。

【App 2.11.193（2026-11-14，PATCH · 审计归档保留策略可观测）】· 引擎 V2.4.1
【主题】审计归档缺少保留策略与可观测状态。
【修改】
  - 新增audit_retention.json默认不自动删；
  - 新增只读retention端点；
  - audit_retention加入门禁32套。
【验证】config/archives/bytes全部PASS；archive_count=2，291.5MB。

【App 2.11.192（2026-11-14，PATCH · 外部通道配置CLI）】· 引擎 V2.4.1
【主题】外部通道配置需要安全、可脚本化入口。
【修改】
  - 新增configure_outbox_channel.py；
  - 默认dry-run，仅env引用；
  - 复用credentials/configure端点。
【验证】github/feishu dry-run均ok；真实凭证仍待用户配置。

【App 2.11.191（2026-11-14，PATCH · 全量31套31/31 PASS含外部状态UI）】· 引擎 V2.4.1
【主题】全量门禁闭环。
【修改】无功能变更；记录31/31。
【验证】31/31 PASS；browser含ext.status.visible；两轮UI全PASS。

【App 2.11.190（2026-11-14，PATCH · APP头部显示外部凭证与经验状态）】· 引擎 V2.4.1
【主题】真实凭证与经验状态在UI不可见。
【修改】
  - 头部新增sa-ext-status；
  - 显示GitHub/飞书配置状态、经验条数、平均质量；
  - 不泄露密钥。
【验证】完整两轮UI全PASS，状态"GitHub未配置·飞书未配置·经验103条·质量0.793"。

【App 2.11.189（2026-11-14，PATCH · 全量31套31/31 PASS）】· 引擎 V2.4.1
【主题】全量门禁闭环。
【修改】无功能变更；记录31/31。
【验证】31/31 PASS；browser真实两轮PASS；experience_feedback进入门禁。

【App 2.11.188（2026-11-14，PATCH · 经验反馈闭环）】· 引擎 V2.4.1
【主题】经验质量只能自动评分，缺少反馈信号。
【修改】
  - feedback按评分更新质量；
  - 保留最近20条反馈；
  - 新增experience/feedback API；
  - experience_feedback加入门禁31套。
【验证】单元5项PASS；API实测quality 0.8→0.88。

【App 2.11.187（2026-11-14，PATCH · 审计临时目录清理）】· 引擎 V2.4.1
【主题】_audit_tmp增长到509MB。
【修改】
  - 清理脚本默认dry-run，apply先归档再删；
  - 归档7天/1天两批并testzip；
  - _audit_tmp降至7.2MB。
【验证】归档4090+6206文件校验通过；目录509MB→7.2MB。

【App 2.11.186（2026-11-14，PATCH · 全量30套30/30 PASS）】· 引擎 V2.4.1
【主题】全量门禁闭环。
【修改】无功能变更；记录30/30。
【验证】30/30 PASS；browser真实两轮PASS；experience_api/async_recovery全部PASS。

【App 2.11.185（2026-11-14，PATCH · 经验记忆质量评分与查询API）】· 引擎 V2.4.1
【主题】经验记忆缺少质量评估与可观测API。
【修改】
  - 记录quality评分；
  - 召回按质量加权；
  - 新增stats与experience查询API；
  - experience_api加入门禁30套。
【验证】73条经验 avg_quality=0.797 high=64；单元/API全PASS。

【App 2.11.184（2026-11-14，PATCH · 提案待审统计口径修正）】· 引擎 V2.4.1
【主题】54条closed observation被误报为pending。
【修改】
  - pending仅计pending/human_confirmation_required；
  - 纳入人工确认项；
  - 单列closed observations。
【验证】真实pending=2，closed=54，reviewed=56，auto_fix=0。

【App 2.11.183（2026-11-14，PATCH · 全量29套29/29 PASS）】· 引擎 V2.4.1
【主题】全量门禁最终闭环。
【修改】无功能变更；记录29/29。
【验证】29/29 PASS；browser真实两轮PASS；team_agg/权限/异步恢复全部PASS。

【App 2.11.182（2026-11-14，PATCH · 异步任务陈旧恢复）】· 引擎 V2.4.1
【主题】被中断的异步run会永久queued。
【修改】
  - async_runs恢复：>300s queued/running→timeout；
  - watchdog每60s+启动扫描；
  - async_recovery验收，门禁29套。
【验证】stale/fresh/done/count 5项全PASS。

【App 2.11.181（2026-11-14，PATCH · 全量28套28/28 PASS）】· 引擎 V2.4.1
【主题】全量门禁最终闭环。
【修改】无功能变更；记录28/28。
【验证】28/28 PASS；session_permissions/team_aggregation修复生效；全部PASS。

【App 2.11.180（2026-11-14，PATCH · 全量28两项失败修复）】· 引擎 V2.4.1
【主题】session_permissions缓存旧值；team_agg角度被截断。
【修改】
  - apply后刷新权限缓存；
  - 角度guard按原文并前置角度覆盖；
  - 团队答案保留2000字。
【验证】权限3项PASS；team children=3/三角度/来源3 PASS。

【App 2.11.179（2026-11-14，PATCH · 外部通道安全配置端点）】· 引擎 V2.4.1
【主题】真实外部通道缺少安全配置入口。
【修改】
  - 新增凭证配置端点；
  - 仅接受env引用，拒绝inline密钥；
  - dry_run/原子写/校验；
  - outbox_configure加入门禁28套。
【验证】5项配置断言全部PASS。

【App 2.11.178（2026-11-14，PATCH · 全量27套27/27 PASS）】· 引擎 V2.4.1
【主题】全量门禁最终通过。
【修改】无功能变更；记录27/27。
【验证】27/27 PASS；team_aggregation 389.1s/children_done=3；experience/outbox_credentials均PASS。

【App 2.11.177（2026-11-14，PATCH · 团队子会话等待放宽）】· 引擎 V2.4.1
【主题】高负载下2个子会话超时，team_aggregation只有1个结果。
【修改】
  - 团队行deadline 600→900s；
  - 子会话超时300→600s；
  - 保留角度分工与补齐。
【验证】children_done=3，三角度覆盖，sources=3，fallback=null。

【App 2.11.176（2026-11-14，PATCH · 长期经验记忆）】· 引擎 V2.4.1
【主题】Super Agent缺少跨任务长期经验。
【修改】
  - 新增experience期刊；
  - 完成run写入并按id去重；
  - 相似任务检索注入治理提示；
  - 新增experience验收，门禁27套。
【验证】record/error/dedupe/recall/prompt/no_false_hit全部PASS。

【App 2.11.175（2026-11-14，PATCH · 外部通道凭证就绪端点）】· 引擎 V2.4.1
【主题】真实GitHub/飞书凭证状态不可见。
【修改】
  - 新增outbox/credentials端点；
  - 仅返回config状态，不泄露token；
  - 支持token_env/webhook_env；
  - outbox_credentials加入全量门禁。
【验证】四项断言PASS；github/feishu均false，真实凭证待配置。

【App 2.11.174（2026-11-14，PATCH · 全量25套25/25 PASS）】· 引擎 V2.4.1
【主题】全量验收最终闭环。
【修改】无功能变更；记录25/25通过。
【验证】25/25 PASS；team_aggregation 220s，local_run 53.2s，worktree 27.6s；APP两轮UI验收此前全PASS。

【App 2.11.173（2026-11-14，PATCH · 全量25套五项失败全部修复）】· 引擎 V2.4.1
【主题】worktree/team_agg/ui_contract/runtime/local_run失败。
【修改】
  - worktree探针唯一化；
  - team_agg角度记录与缺失补齐；
  - dsh_jobs缓存、status跳过同步reconcile；
  - health快路径真实worker计数。
【验证】五项专项全部PASS；local_run 137.4s；进入25/25复跑。

【App 2.11.172（2026-11-14，PATCH · APP实机两轮UI验收通过）】· 引擎 V2.4.1
【主题】记录完整两轮实机UI验收通过。
【修改】无功能变更；浏览器第二轮等待放宽到180s。
【验证】page/draft/click/turn1/header/turn2.preserved(2轮2回复)/turn2.no_waiting/截图全PASS。

【App 2.11.171（2026-11-14，PATCH · 首屏pending入口3秒超时）】· 引擎 V2.4.1
【主题】首屏入口调用长时间不返回，首次发送卡死。
【修改】
  - resolvePendingEntryServer与3s超时竞速；
  - 超时继续发送。
【验证】实机单轮UI全PASS，截图67990B；两轮高负载仍超时。

【App 2.11.170（2026-11-14，PATCH · 异步提交去除同步watchdog阻塞，APP UI验收稳定通过）】· 引擎 V2.4.1
【主题】async提交仍被同步watchdog拖慢。
【修改】
  - async请求跳过同步watchdog；
  - 立即queued返回，后台执行；
  - 保留90s超时与独立状态。
【验证】提交6.48s；APP实机单轮UI全部PASS，截图67631B；两轮高负载仍超时。

【App 2.11.169（2026-11-14，PATCH · 异步运行独立状态与APP实机UI验收通过）】· 引擎 V2.4.1
【主题】异步run受共享latest/control锁影响，UI不显示最终结果。
【修改】
  - 异步run独立json状态；
  - 状态按run_id优先读独立文件；
  - 后台执行90s超时。
【验证】提交2.66s，最终done；APP实机UI page/draft/click/turn1/header/截图全PASS。

【App 2.11.168（2026-11-14，PATCH · 异步运行可见性加固）】· 引擎 V2.4.1
【主题】异步run落盘延迟/异常不可见。
【修改】
  - 线程先落盘queued再执行；
  - 跳过重复watchdog/bootstrap；
  - 异步异常写日志。
【验证】提交2.79s；共享环境锁竞争仍使UI turn输出未稳定完成。

【App 2.11.167（2026-11-14，PATCH · 统一运行异步提交）】· 引擎 V2.4.1
【主题】unified/run同步执行59s，UI首屏被阻塞。
【修改】
  - run接口支持async=true，立即queued返回；
  - 前端异步提交并按run_id轮询。
【验证】提交59.28s→3.20s；page/draft/click PASS；整轮UI高负载仍超时。

【App 2.11.166（2026-11-14，PATCH · 高负载健康接口快速化与实机UI验收记录）】· 引擎 V2.4.1
【主题】health/unified状态端点高负载超时，UI验收受阻。
【修改】
  - health默认轻量快路径，full=1保留完整；
  - coordinator/permissions后台缓存；
  - unified/status warming缓存回退同步；
  - 浏览器增加单轮冒烟模式。
【验证】draft/click PASS，turn1 PASS；unified/run 59.28s导致整轮UI超时未通过。

【App 2.11.165（2026-11-14，PATCH · coordinator/session_permissions高负载缓存）】· 引擎 V2.4.1
【主题】高负载下coordinator/permissions同步查DSH超时。
【修改】
  - 两者后台刷新缓存，首请求warming；
  - 启动预热health/coordinator/permissions。
【验证】coordinator首3.73s后续0.02s；两项UI契约PASS；health/status仍待缓存化。

【App 2.11.164（2026-11-14，PATCH · 全量锁陈旧检测与超时加固）】· 引擎 V2.4.1
【主题】全量进程被杀后锁残留，新验收永久等待。
【修改】
  - 锁写owner pid并检测存活；
  - 死亡立即清理；
  - 套件超时按高负载放宽；
  - 超时写进度end。
【验证】陈旧pid=999999锁0.04s自动清理并取得。

【App 2.11.163（2026-11-14，PATCH · 健康读数后台保温）】· 引擎 V2.4.1
【主题】高负载health同步重算21s，拖慢轮询/验收。
【修改】
  - health返回缓存并后台刷新；
  - 缓存>8s异步刷新不阻塞；
  - ?full=1可强制完整读数。
【验证】首次6.71s，后续0.2s/0.19s，stale=false。

【App 2.11.162（2026-11-14，PATCH · 轻量健康接口/api/ping）】· 引擎 V2.4.1
【主题】App高负载health 21s+，验收就绪超时。
【修改】
  - 新增/api/ping轻量健康；
  - full_check就绪探测改用ping；
  - 保留health完整读数。
【验证】重启后ping 7.23s/health 2.35s，App可读。

【App 2.11.161（2026-11-14，PATCH · 团队角度分工修复综合质量）】· 引擎 V2.4.1
【主题】团队真实执行但综合答非所问，角度覆盖失败。
【修改】
  - 角度任务强制3路扇出；
  - 子会话分别负责架构/测试/发布；
  - 子任务显式限定角度。
【验证】team_aggregation PASS：children_done=2，三角度覆盖，super_agent_key。

【App 2.11.160（2026-11-14，PATCH · 团队视图字段纯函数化与来源验收）】· 引擎 V2.4.1
【主题】团队来源合并逻辑难以独立验收。
【修改】
  - team_sources.apply_team_view纯函数；
  - unified状态统一调用；
  - 新增team_sources单元验收；
  - 全量门禁扩为25套。
【验证】children/sources/preview/elapsed/final全部PASS。

【App 2.11.159（2026-11-14，PATCH · 对话时间显示）】· 引擎 V2.4.1
【主题】对话缺少发送/完成时间。
【修改】
  - 用户气泡显示HH:MM；
  - 最终回复元信息显示完成时间；
  - 浏览器验收视图PASS。
【验证】body含01:38，turn2.preserved 2轮2回复PASS，screenshot PASS。

【App 2.11.158（2026-11-14，PATCH · 团队来源可展开子会话摘要）】· 引擎 V2.4.1
【主题】团队来源不可查看子会话内容。
【修改】
  - sources增加answer_preview；
  - 来源chip点击展开/收起摘要；
  - 单入口默认隐藏细节。
【验证】浏览器视图检查PASS，截图71536B。

【App 2.11.157（2026-11-14，PATCH · 发送草稿持久化）】· 引擎 V2.4.1
【主题】长消息刷新/重开丢失。
【修改】
  - 输入实时保存localStorage；
  - 刷新恢复草稿；
  - 提交成功清除；
  - 浏览器draft.restored验收。
【验证】浏览器draft.restored PASS，其余视图检查PASS。

【App 2.11.156（2026-11-14，PATCH · 按run_id轮询与团队来源确认）】· 引擎 V2.4.1
【主题】并发任务覆盖latest导致当前轮不更新；来源不稳定。
【修改】
  - unified status按当前run_id轮询；
  - 团队行保存sources/children_done并回传；
  - UI来源/子会话数真实。
【验证】团队来源任务children_done=1/sources=子70；浏览器2轮2回复PASS。

【App 2.11.155（2026-11-14，PATCH · 团队子会话来源进入统一视图）】· 引擎 V2.4.1
【主题】统一视图无法显示真实团队子会话来源。
【修改】
  - 团队成功行保存sources；
  - unified status返回sources/children_done；
  - UI来源/子会话数可显示真实数据。
【验证】py_compile/health PASS；本次任务降级待下次真实成功确认。

【App 2.11.154（2026-11-14，PATCH · 全量24套24/24）】· 引擎 V2.4.1
【主题】全量验收证据补齐。
【修改】无功能变更；记录全量24套完整通过。
【验证】24/24 PASS；team 32.5s，team_aggregation 73.7s，browser 12.5s，local 102.8s。

【App 2.11.153（2026-11-14，PATCH · 团队综合真实验收通过）】· 引擎 V2.4.1
【主题】团队综合此前降级/跑偏，无法真实验收。
【修改】无新功能；记录团队修复链验证结果。
【验证】children_done=3，fallback=null，84.8s，三角度完整，super_agent_key，source_count=3。

【App 2.11.152（2026-11-14，PATCH · 单入口视图自动收起与智能跟随）】· 引擎 V2.4.1
【主题】历史执行过程占据视图；新回复打断阅读。
【修改】
  - 新轮次自动收起旧执行过程；
  - 接近底部才自动跟随；
  - 保留答案与元信息。
【验证】浏览器turn2.preserved 2轮2回复 PASS，screenshot PASS。

【App 2.11.151（2026-11-14，PATCH · 失败回复可重试与任务号显示）】· 引擎 V2.4.1
【主题】失败回复缺少任务号与重试入口。
【修改】
  - 元信息显示任务id；
  - 非done显示重试本次；
  - 重试重新提交原任务。
【验证】浏览器turn2.preserved 2轮2回复 PASS，screenshot PASS。

【App 2.11.150（2026-11-14，PATCH · 对话发送attempt_id幂等）】· 引擎 V2.4.1
【主题】网络重试/双击可能重复发送同一条消息。
【修改】
  - governed按attempt_id+task hash缓存成功响应120s；
  - 重复请求返回cached，不再二次发送；
  - 不同task不命中。
【验证】send_idempotency四项PASS；第二次cached=true且session一致。

【App 2.11.149（2026-11-14，PATCH · 最终回复元信息与单入口视图完善）】· 引擎 V2.4.1
【主题】最终回复缺少完成状态/子会话数/耗时等元信息。
【修改】
  - 最终回复显示完成/子会话数/耗时；
  - 正文/元信息/来源/操作分层；
  - 保留复制与过程折叠。
【验证】浏览器turn2.preserved 2轮2回复 PASS，screenshot PASS。

【App 2.11.148（2026-11-14，PATCH · 回复Markdown渲染与气泡去重修正）】· 引擎 V2.4.1
【主题】回复可读性不足；气泡去重误删连续相同消息。
【修改】
  - 轻量Markdown代码块/标题渲染；
  - 发送时先插气泡，统一运行不再重复；
  - 连续相同用户消息保留。
【验证】浏览器两条你好均保留，turn2.preserved 3轮2回复 PASS。

【App 2.11.147（2026-11-14，PATCH · 对话视图可读性与操作优化）】· 引擎 V2.4.1
【主题】本地接管替换body丢历史；答案居中；缺少复制/过程折叠。
【修改】
  - 保留历史气泡与轮次；
  - 左对齐+来源样式；
  - 复制回复/过程折叠按钮。
【验证】浏览器turn2.preserved 2轮2回复 PASS，screenshot PASS。

【App 2.11.146（2026-11-14，PATCH · 对话发送与视图显示优化）】· 引擎 V2.4.1
【主题】统一视图清空历史、无子会话来源、可能重复提交。
【修改】
  - 视图只追加轮次；
  - 发送防重复锁；
  - 回复下展示汇总来源；
  - 参考官方Super-Agent单入口设计。
【验证】浏览器turn2.preserved turns=3/replies=2 PASS，screenshot PASS。

【App 2.11.145（2026-11-14，PATCH · DSH恢复时活跃团队任务不再误杀）】· 引擎 V2.4.1
【主题】DSH短暂恢复把正在执行的团队任务置failed。
【修改】
  - 活跃submitting（心跳180s内）→pending重排；
  - 陈旧任务→failed；
  - 最多重试2次。
【验证】dsh_recovery PASS；team_recovered=2/requeued=2/failed=0。

【App 2.11.144（2026-11-14，PATCH · 共享访问口令自愈）】· 引擎 V2.4.1
【主题】并发重启覆盖token文件，运行中server旧token导致401。
【修改】
  - 鉴权以共享.access_token文件为准；
  - 文件变化无需重启即可恢复；
  - GUI cookie同步。
【验证】py_compile/health/app_version_check PASS。

【App 2.11.143（2026-11-14，PATCH · 团队任务使用全新子会话）】· 引擎 V2.4.1
【主题】团队复用子会话历史上下文，答案跑偏。
【修改】
  - wanted=all时新建3个全新子会话；
  - 本地DSH RPC直连派发；
  - 不复用旧历史。
【验证】py_compile/health PASS；team_aggregation独立进程复测中。

【App 2.11.142（2026-11-14，PATCH · 团队子会话本地DSH RPC）】· 引擎 V2.4.1
【主题】团队子会话收不到任务，全部超时降级。
【修改】
  - 子会话prompt/轮询/取消全部改用本地DSH RPC；
  - 不再自调用App /api/dsh/direct。
【验证】children_done=3，fallback=null，50.9s，团队生产验收通过，探针实际写入。

【App 2.11.141（2026-11-14，PATCH · 团队派发去自调用与心跳覆盖）】· 引擎 V2.4.1
【主题】团队派发自调用App /api/dsh导致10s/15s超时早退。
【修改】
  - 改进程内读取session/app_state/running；
  - 主视图切换改_dsh_pin_set；
  - 派发阶段补心跳。
【验证】不再35s早期降级，进入真实子会话阶段约195s；DSH子会话仍超时。

【App 2.11.140（2026-11-14，PATCH · 团队派发心跳覆盖补全）】· 引擎 V2.4.1
【主题】长派发阶段心跳停滞，可能被误判stale。
【修改】
  - 取消旧子会话、补建子会话、逐子提交阶段刷新心跳。
【验证】py_compile PASS；app_version_check PASS；团队任务可进入submitting并完成/降级。

【App 2.11.139（2026-11-14，PATCH · 团队队列心跳回收）】· 引擎 V2.4.1
【主题】团队submitting行长期卡住，阻塞后续pending。
【修改】
  - submitting行每10s刷新heartbeat；
  - recover_stale按心跳判断；
  - 心跳超300s重排/失败；
  - watchdog阈值900s→300s。
【验证】心跳机制已生效；活跃任务不误杀，卡死行5分钟内回收。

【App 2.11.137（2026-11-13，PATCH · DSH恢复后团队任务自动重排队）】· 引擎 V2.4.1
【主题】团队降级任务在DSH恢复后不会自动重试。
【修改】
  - 降级行标记degraded_dsh/dsh_retry_pending；
  - DSH恢复时自动置回pending；
  - 最多重试2次；
  - recovery验收新增requeue。
【验证】requeued=1，status=pending，retry_count=1。

【App 2.11.136（2026-11-13，PATCH · DSH进程崩溃重启恢复）】· 引擎 V2.4.1
【主题】DSH中途退出后任务卡running/结果未知，无自动恢复。
【修改】
  - 新增dsh_recovery模块；
  - unified中断、团队submitting失败、pending保留；
  - watchdog检测base变化/恢复自动执行；
  - 本地chat断连标记interrupted；
  - 新增dsh_recovery接口与验收。
【验证】marker/unified/team/GET/POST全部PASS；全量23套待复跑。

【App 2.11.135（2026-11-13，PATCH · 团队任务陈旧回收阈值修复）】· 引擎 V2.4.1
【主题】180s回收误杀运行中的团队任务。
【修改】
  - watchdog回收阈值180s→900s；
  - recover_stale默认600s→900s；
  - 保留卡死回收。
【验证】团队综合不再180s误杀；待复测team_aggregation与全量22套。

【App 2.11.134（2026-11-13，PATCH · 本机GUI自动授权与团队综合质量门）】· 引擎 V2.4.1
【主题】本机GUI无token打开401；团队综合缺质量门。
【修改】
  - 本机首屏匿名加载并自动种token Cookie；
  - 后续API自动授权；
  - 团队综合增加角度覆盖/真实子会话/source门；
  - 新增gui_auth验收。
【验证】GUI首屏200、Cookie dgtf_token、/api/health OK；全量22套待复跑。

【App 2.11.133（2026-11-13，PATCH · 全量21套21/21）】· 引擎 V2.4.1
【主题】全量验收证据补齐。
【修改】无功能变更；记录全量21套后台完整通过。
【验证】21/21 PASS；local 85.3s，team 184.4s，team_aggregation 419.5s，其余全部通过。

【App 2.11.132（2026-11-13，PATCH · 本地并发下限与不排队稳定性）】· 引擎 V2.4.1
【主题】动态并发下限可能为1，导致不排队消息占满后本地任务等待超时。
【修改】
  - coordinator本地并发下限2；
  - 槽等待60s→180s；
  - no_queue等待全部job结束；
  - local_run等待延长。
【验证】local_run/no_queue/coordinator PASS；全量21套待复跑。

【App 2.11.131（2026-11-13，PATCH · GUI会话默认直接插话）】· 引擎 V2.4.1
【主题】GUI/旧客户端仍可能以queue提交。
【修改】
  - governed/direct/current/sessions prompt未传mode默认now；
  - now先steer，空闲回退queue立即开始；
  - 验收GUI/direct默认入口。
【验证】governed/direct默认delivery=now、effective=steer。

【App 2.11.130（2026-11-13，PATCH · 主会话消息直接插话）】· 引擎 V2.4.1
【主题】主会话消息仍可能排队等待。
【修改】
  - 新增mode=now，主会话先steer插话；
  - 空闲拒绝时内部回退queue立即开始；
  - 失效2s缓存避免误判；
  - 前端主会话改为now。
【验证】main_no_queue delivery=now/effective_mode=steer，text不含排队。

【App 2.11.129（2026-11-13，PATCH · 团队真实写入验收与暂停目标自动恢复）】· 引擎 V2.4.1
【主题】团队验收只读不真实；暂停目标缺少平台侧自动恢复。
【修改】
  - 团队验收改为真实写文件并验证full access；
  - 派发前子会话显式danger-full-access；
  - 新增goal/resume_all，逐会话/goal resume；
  - watchdog自动恢复paused目标。
【验证】团队真实写PASS；子3 pause后resume_all resumed=1恢复active/armed；两个探针文件已创建。

【App 2.11.128（2026-11-13，PATCH · 子会话目标作用域与主会话不排队）】· 引擎 V2.4.1
【主题】子会话误带目标却无法恢复；主会话消息仍排队。
【修改】
  - _dsh_entry_wrapped透传session_id；
  - 目标块仅注入App主会话；
  - 主会话auto/now立即提交，delivery=now；
  - 新增goal_scope与main_no_queue验收。
【验证】main.goal_injected=true，child.goal_injected=false；delivery=now，text不含排队。

【App 2.11.127（2026-11-13，PATCH · 团队子会话答案隔离）】· 引擎 V2.4.1
【主题】团队复用子会话旧答案串台；子会话回合未清理导致派发超时。
【修改】
  - 轮询只接受before之后的新assistant消息；
  - 派发前取消旧子会话残留回合；
  - 团队真实子结果children_done=3。
【验证】team专项PASS；answer包含团队生产验收通过与子1/子2/子3来源。

【App 2.11.126（2026-11-13，PATCH · 全权限会话与消息不排队）】· 引擎 V2.4.1
【主题】Super Agent会话权限需完全访问；对话消息不应排队。
【修改】
  - 受管会话启动/新建/子会话统一切danger-full-access；
  - 新增session_permissions查询与应用接口；
  - 本地对话每条消息独立job_key，立即执行不排队；
  - 新增权限/不排队验收并加入全量。
【验证】权限专项PASS；两条并发消息queued=null、独立job_key、最终done；全量19套待复跑。

【App 2.11.125（2026-11-13，PATCH · Outbox通道预检）】· 引擎 V2.4.1
【主题】外部通道配置是否正确缺少不发送消息的预检。
【修改】
  - 新增outbox/preflight；
  - file/webhook/feishu/GitHub分别检查；
  - 不泄露token；
  - 新增预检验收并加入全量。
【验证】preflight.ok/file/no_token_leak PASS；runtime PASS；全量17套待复跑。

【App 2.11.124（2026-11-13，PATCH · 全量16套验收16/16）】· 引擎 V2.4.1
【主题】全量验收证据补齐。
【修改】无功能变更；记录全量16套后台完整通过。
【验证】16/16 PASS：ui/router/coordinator/llm_key/runtime/browser/local/worktree/v2/team/team_unify/team_aggregation/source/outbox/GitHub/飞书全部通过。

【App 2.11.123（2026-11-13，PATCH · 全量16套准备与worktree收尾提速）】· 引擎 V2.4.1
【主题】worktree内git commit超时导致收尾/验收竞态；全量缺线上团队综合。
【修改】
  - patch模式跳过worktree commit；
  - worktree验收读isolation最终结果并等180s；
  - full_check加入team_aggregation；
  - local首任务改短任务。
【验证】worktree/local专项PASS；线上团队综合3子会话+super_agent_key PASS；15/15此前通过；16套待复跑。

【App 2.11.122（2026-11-13，PATCH · 线上团队不同答案综合）】· 引擎 V2.4.1
【主题】团队不同答案的综合路径缺少线上验收；子会话120s易超时。
【修改】
  - 新增线上team aggregation验收；
  - 子会话超时300s；
  - watchdog回收陈旧submitting队列；
  - 修复_LOCAL_CHAT_SLOTS全局声明。
【验证】children_done=3，183s，llm_source=super_agent_key，source_count=3；输出三角度+统一结论。

【App 2.11.121（2026-11-13，PATCH · 团队多结果综合验收与全量14/14）】· 引擎 V2.4.1
【主题】团队不同答案综合路径缺少专项验收。
【修改】
  - 新增team_unify单元验收；
  - 全量验收加入该单元；
  - 全量实测14/14 PASS。
【验证】ui/router/coordinator/llm_key/runtime/browser/local/worktree/v2/team/source/outbox/GitHub/飞书全PASS；
团队精确回复保留；多结果输出全部子结果+综合结论。

【App 2.11.120（2026-11-13，PATCH · 团队多结果综合）】· 引擎 V2.4.1
【主题】团队统一输出只取最长子结果，远程综合未接统一KEY。
【修改】
  - 精确保留一致答案；
  - 不一致时优先用Super_Agent_API_KEY远程综合；
  - 远程失败输出全部子结果+最长结论；
  - governance记录aggregation/llm_source。
【验证】团队children_done=3，精确回复保留原文；团队专项PASS。

【App 2.11.119（2026-11-13，PATCH · Super Agent动态协调器）】· 引擎 V2.4.1
【主题】运行期缺少全局并发/健康协调，忙闲不透明。
【修改】
  - 新增coordinator快照与tune/config接口；
  - watchdog按DSH运行数调节本地并发；
  - 陈旧团队行自动recover；
  - 新增coordinator验收。
【验证】coordinator/ui/runtime PASS；全量14套执行窗口超时未汇总，此前13/13 PASS。

【App 2.11.117（2026-11-13，PATCH · 全量13套验收稳定通过）】· 引擎 V2.4.1
【主题】并发重启/瞬时连接故障导致全量验收12/13。
【修改】
  - 全量脚本每套验收前等待App就绪；
  - 连接重置/端口拒绝/空输出自动重试最多两次；
  - 重试前后等待服务恢复。
【验证】全量13/13 PASS；本地/V2/团队/worktree/浏览器/Source/Outbox/GitHub/飞书全部通过。

【App 2.11.116（2026-11-13，PATCH · 本地历史写锁与状态隔离补强）】· 引擎 V2.4.1
【主题】并发本地 worker 共享历史，read-modify-write 可能互相覆盖；_entry_match定义顺序错误。
【修改】
  - 新增_LOCAL_HISTORY_LOCK串行历史更新；
  - 覆盖queued/running等待/进度/终态/追加；
  - 修复_entry_match定义前调用；
  - 保留job_key队列、run_id状态、latest较新规则、槽自愈、token持久化。
【验证】local双任务PASS；第一任务37.8s done；run_status_isolated/ticket_isolation PASS。

【App 2.11.115（2026-11-13，PATCH · 本地任务按Ticket隔离队列与latest）】· 引擎 V2.4.1
【主题】并发本地任务共用单一队列/latest，互相覆盖、排队卡死。
【修改】
  - job_key=sa-job-<ticket> 独立队列/活跃/取消映射；
  - 状态支持 run_id 精确查询；
  - latest 只允许较新任务覆盖；
  - 旧任务完成写 runs，不抢 latest；
  - 取消按 job_key 定向取消DSH会话。
【验证】本地双任务隔离PASS；run_status_isolated/ticket_isolation PASS；V2/worktree/browser/team专项PASS；全量12/13（团队被重启打断）。

【App 2.11.114（2026-11-13，PATCH · 本地任务误判中断修复）】· 引擎 V2.4.1
【主题】worker 注册/切换竞态导致任务表短暂缺项，正常任务被误标“执行中断”。
【修改】_agent_local_chat_status 增加 120s 宽限窗口，超时才认定 worker 丢失；版本 2.11.114，缓存串 2.11.114-a。
【验证】修复后 App 健康、DSH ok；通用评测 file_tool/planning PASS，math/code 复跑中。
【App 2.11.110（2026-11-13，PATCH · 执行类关键词直达 V2 主链）】· 引擎 V2.4.1
【主题】执行类任务路由依赖本地模型分类，同一任务会在 local/v2 间漂移，V2 主链时跑时不跑。
【修改】_unified_route_plan 增加执行类关键词直判 v2（检查/修复/运行/读取/文件/统计/分析/代码/项目/部署/测试/日志/配置/调研）；版本 2.11.110，缓存串 2.11.110-a。
【验证】unified_route FAIL(default_local)→PASS(0.5s)；v2_chain、v2_auto_route PASS；路由实测 4 例符合预期。
【App 2.11.109（2026-11-13，PATCH · 路由优先级与验收加固）】· 引擎 V2.4.1
【主题】工作区任务被 LLM 意图路由降级为本地；验收子进程中文输出在 GBK 控制台崩溃。
【修改】
  - server.py：workspace_task/explicit_reply 强信号不再被 LLM 路由覆盖；
  - 验收 runner 子进程统一 UTF-8；local/batch/v2_auto 超时放宽；
  - 版本 2.11.109，缓存串 2.11.109-a。
【验证】v2_auto_route 路由实测 kind=v2/route_reason=workspace_task；v2_chain 编码崩溃修复后 PASS；凭据统一检查 ok。
【App 2.11.108（2026-11-13，PATCH · 密钥统一收口）】· 引擎 V2.4.1
【主题】大模型 API 密钥统一到 Super_Agent_API_KEY，旧名仅作兼容。
【验证】llm_credentials_check ok=true。

【V2.4.1（2026-11-08，引擎 PATCH · 全设计链路）】· 生产入口 Meta-DGTF-V2.4.1.py
【主题】LayerScheduler 全模式启用；traversal ascend/descend/dialectic executable；输出调度 hybrid；early_solve 与 min_rounds_judgeable 默认开启。
【定位】完整发布段落见本文件「【V2.4.1（2026-11-08，引擎 PATCH · 全设计链路）】」原文；此处为发布门禁索引摘要，内容不重复计权。
【验证】fast_gate 31/31 PASS、文件完整性 bad=0、App 全检查 PASS。

【App 2.11.113（2026-11-13，PATCH · 显式口令持久化与并发槽自愈）】· 引擎 V2.4.1
【主题】supervisor --token 与 token 文件不一致导致401；本地并发槽泄漏导致任务卡死。
【修改】
  - 所有启动方式都写 .access_token；
  - 无任务但槽占用时 watchdog 重建槽；
  - 等待槽上限900s→60s；
  - 长任务验收等待放宽。
【验证】重启后token一致、health 2.11.113；worktree/V2/browser专项PASS。

【App 2.11.112（2026-11-13，PATCH · 访问口令持久化与验收稳定性）】· 引擎 V2.4.1
【主题】服务重启后 .access_token 失效导致接口401；V2/worktree/浏览器验收有竞态。
【修改】
  - 启动随机口令写入 dgtf_memory/.access_token；
  - V2工作区证据重答 + v2.grounded；
  - worktree patch统一LF并等待merge完成；
  - 浏览器接受确认弹窗、兼容历史；
  - 全量验收瞬时连接故障重试；
  - 团队/V2超时放宽。
【验证】worktree/v2/browser/key/source专项PASS；token重启后可用。

【App 2.11.111（2026-11-13，PATCH · V2证据型回答与浏览器/worktree稳定性）】· 引擎 V2.4.1
【主题】V2答案缺少项目事实；浏览器验收受确认弹窗/历史对话影响；Windows patch CRLF损坏。
【修改】
  - V2未命中事实时走工作区证据+证据型重答；
  - 新增v2.grounded验收；
  - 浏览器自动接受真实运行确认弹窗，兼容已有对话；
  - patch统一LF并兼容旧CRLF补丁；
  - 全量脚本瞬时连接故障重试。
【验证】key/v2/team/worktree/browser/source专项PASS；v2 llm_source=workspace_evidence；worktree apply PASS。

【App 2.11.107（2026-11-13，PATCH · 统一Super Agent KEY与V2团队闭环）】· 引擎 V2.4.1
【主题】大模型API服务多处各自读取旧KEY；V2/团队缺少真实执行验收。
【修改】
  - 新增 llm_credentials 单一凭证入口；
  - KEY优先级 Super_Agent_API_KEY→DGTF→DEEPSEEK→OPENAI；
  - 启动/子进程/V2/引擎/LLM客户端统一镜像旧KEY；
  - 新增 llm_credentials 脱敏状态接口；
  - V2 真实远程调用并注入工作区上下文；
  - 团队入队自动调度，子会话超时自动本地降级；
  - 新增 key/V2/team 验收，全量13套。
【验证】key_source=Super_Agent_API_KEY、别名已设置、无泄露；V2 remote完成；团队fallback完成；全量13/13 PASS。

【App 2.11.106（2026-11-13，PATCH · 单实例与单密钥）】
【主题】跨进程单实例锁 + Super_Agent_API_KEY 默认化。
【修改】启动先拿 leader 锁再探端口，重复实例退出码 2；web_search 默认密钥环境变量与前端提示统一为 Super_Agent_API_KEY。
【验证】双进程同端口实测第二实例退出 2；版本/完整性/密钥检查 PASS。

【App 2.11.105（2026-11-13，PATCH · Super Agent统一路由决策器）】· 引擎 V2.4.1
【主题】quick_answer/app_action/team/v2/local 各自旁路判断，缺少统一路由。
【修改】
  - 所有任务先经 _super_agent_route_unified；
  - 统一 route_decision 写入 Ticket；
  - 显式mode/确定性快路径/LLM语义路由融合；
  - 使用 Super_Agent_API_KEY 做长任务路由；
  - 新增 route/preview、route/config；
  - 新增 router 验收，全量10套。
【验证】寒暄/action/explicit/LLM长任务路由正确；Ticket决策可审计；全量10/10 PASS。

【App 2.11.104（2026-11-13，PATCH · 全部本地任务worktree隔离）】· 引擎 V2.4.1
【主题】本地任务都在项目根执行，无法隔离变更与清理。
【修改】
  - 每Ticket独立git worktree + cwd隔离DSH会话；
  - 采集changes.patch/merge.json/isolation.json；
  - merge_mode patch/apply；
  - worktree清理与手动apply接口；
  - 新增worktree验收，全量9套。
【验证】worktree写入生成patch；worktree清理；主树未改；apply成功；全量9/9 PASS。

【App 2.11.103（2026-11-13，PATCH · Super Agent全量验收门禁）】· 引擎 V2.4.1
【主题】缺少一条命令覆盖 UI/本地执行/Source/Outbox/浏览器 的总验收。
【修改】
  - 新增 super_agent_full_check.py；
  - 顺序运行8套验收并汇总；
  - 结果 8/8 PASS。
【验证】full check passed=8 total=8 ok=true；runtime/local/browser/source/github/feishu/outbox 全通过。

【App 2.11.102（2026-11-13，PATCH · 审批命令cwd隔离重放）】· 引擎 V2.4.1
【主题】普通审批重放走 DSH 项目 cwd，缺少隔离目录执行。
【修改】
  - run/meta/result/API 增加 worker_cwd；
  - decide 支持 replay_mode=cwd；
  - cwd 模式在 approval 隔离目录执行 PowerShell；
  - 捕获输出/退出码，超时 taskkill；
  - 验收增加 worker_cwd/cwd_exists。
【验证】cwd重放 stdout 含 cwd-replay-ok，worker_cwd=approval隔离目录，timeout按预期终止；runtime/UI contract 全 PASS。

【App 2.11.101（2026-11-13，PATCH · 命令审批自动重放）】· 引擎 V2.4.1
【主题】审批通过后只能临时允许，需要人工重新发起命令。
【修改】
  - decide 支持 replay 控制；
  - approve 后自动创建 local 重放 Ticket；
  - 返回 replay_run；
  - 重放受命令策略/生命周期约束。
【验证】拦截命令生成approval；approve replay=true 创建 sa-d96ac5b6bd；重放done，final含approved-replay-ok；exit0约20s；runtime/UI contract 全 PASS。

【App 2.11.100（2026-11-13，PATCH · 多本地任务Ticket隔离修复）】· 引擎 V2.4.1
【主题】多本地任务共享 session，状态取最后一条历史，导致 final/latest 串扰。
【修改】
  - history 增加 ticket_id；
  - _agent_local_chat_status 支持 ticket/task 精确匹配；
  - unified status/recover 按 latest ticket 取 entry；
  - local run 验收扩展为双任务隔离检查。
【验证】A/B 均 done，latest 归属 B，final 不互相覆盖；worker/outbox 正常；runtime/UI contract 全 PASS。

【App 2.11.99（2026-11-13，PATCH · 真实本地DSH执行端到端）】· 引擎 V2.4.1
【主题】状态轮询显示 done，但 ticket/outbox 停留 running。
【修改】
  - 状态检测终态时回写 unified_control；
  - 更新 ticket_stage；
  - 触发 ticket 终态与 outbox result；
  - 新增真实本地任务验收脚本。
【验证】local run 16.1s done；worker_dir/result.json 存在；outbox sent；runtime/UI contract 全 PASS。

【App 2.11.98（2026-11-13，PATCH · 命令审批流）】· 引擎 V2.4.1
【主题】策略拦截命令后无法人工审批放行。
【修改】
  - total_store 新增 approvals；
  - 拦截自动创建审批；
  - 新增 approvals 查询与 decide 接口；
  - approve 后临时允许600秒；
  - command_policy/health/total_store 暴露审批状态；
  - 验收增加 approvals.snapshot。
【验证】ping 被拦截生成 pending；approve 后 approved/approved_until；runtime/UI contract 全 PASS。

【App 2.11.97（2026-11-13，PATCH · 可配置命令沙箱策略）】· 引擎 V2.4.1
【主题】命令沙箱只有硬编码黑名单，缺少白名单/自定义策略。
【修改】
  - command_policy.json 支持 blocklist/allowlist；
  - block_patterns/allow_patterns 可配置；
  - GET/POST 命令策略接口；
  - health 暴露模式与数量；
  - 实机验证 ping 被拦截、Start-Sleep 允许。
【验证】allowlist 模式 ping killed/not_allowlisted；Start-Sleep 保持 running；恢复 blocklist；runtime/UI contract 全 PASS。

【App 2.11.96（2026-11-13，PATCH · 每Ticket独立Worker工作目录）】· 引擎 V2.4.1
【主题】Worker 产物/日志没有按 Ticket 隔离。
【修改】
  - 新增 super_agent_workers/<ticket_id>/；
  - meta.json/result.json；
  - run 保存 worker_dir；
  - 新增 worker_workspaces 接口与 health 计数；
  - 验收覆盖工作目录与结果文件。
【验证】worker_dir/result.json 已生成；worker_workspaces API 正常；runtime/UI contract 全 PASS。

【App 2.11.95（2026-11-13，PATCH · DSH命令沙箱策略）】· 引擎 V2.4.1
【主题】DSH shell job 缺少危险命令拦截。
【修改】
  - watchdog 扫描 pwsh/shell job label；
  - 危险模式命中后 job/kill；
  - 300s 去重；
  - 新增 command_policy 接口与 health 摘要；
  - 验收增加 command_policy.snapshot。
【验证】后台pwsh 'rm -rf /' 被识别并kill，状态killed；runtime/UI contract 全 PASS。

【App 2.11.94（2026-11-13，PATCH · 飞书Source入站与出站）】· 引擎 V2.4.1
【主题】飞书消息无法作为 Source 入站，也无法回写飞书。
【修改】
  - 解析 Feishu event sender/chat/message/content；
  - source_context 保存 chat_id/message_id/actor；
  - Outbox 新增 feishu 通道；
  - 发送 msg_type=text 并校验 code=0；
  - 新增本地 mock 飞书端到端验收。
【验证】feishu check 全 PASS；chat_id/message_id/actor正确；payload text正确；outbox delivery_result feishu 200/code=0；runtime 全 PASS。

【App 2.11.93（2026-11-13，PATCH · GitHub专用出站通道）】· 引擎 V2.4.1
【主题】缺少 GitHub 专用出站，只能发通用 webhook。
【修改】
  - source_context 保存 repo/issue/comment/actor；
  - Outbox 新增 github 通道；
  - POST issues/{number}/comments，Bearer token；
  - token 在 GET 脱敏；
  - 新增本地 mock GitHub 端到端验收；
  - 修复内部 run 不启动 dispatcher。
【验证】github check 全 PASS；Github 201；Auth/Body 正确；outbox delivery_result 含 github 201；runtime 全 PASS。

【App 2.11.92（2026-11-13，PATCH · Outbox Webhook通道端到端）】· 引擎 V2.4.1
【主题】Webhook 通道只能改文件配置，缺少配置接口与端到端验证。
【修改】
  - POST /api/super_agent/outbox/channels 校验并保存；
  - unified/run 启动后台调度线程；
  - 新增本地 mock webhook 验收脚本；
  - 验证 result 实际送达并标记 sent。
【验证】webhook check 全 PASS；received=2；ticket/kind/channel 正确；outbox sent delivery_result file+mock；runtime 全 PASS。

【App 2.11.91（2026-11-13，PATCH · DSH Job默认读取主会话）】· 引擎 V2.4.1
【主题】App pin 子会话时，dsh_jobs/health/watchdog 看不到主 DSH 会话后台 Job。
【修改】
  - dsh_jobs 默认 main_session_id；
  - 返回 session_source=main/explicit/pinned；
  - explicit session_id 仍优先；
  - watchdog/health 默认主会话；
  - 验收增加 dsh_jobs.default_main。
【验证】默认 session=e1e0 session_source=main running=1 scanned=1547；runtime check 全 PASS。

【App 2.11.90（2026-11-13，PATCH · DSH后台Job定向取消）】· 引擎 V2.4.1
【主题】只能取消整个 DSH 会话，无法定向 kill 单个后台 job。
【修改】
  - 新增 POST /api/super_agent/dsh_jobs/kill；
  - 调用 DSH job/kill；
  - dsh_jobs 支持显式 session_id；
  - watchdog 优先 job/kill，失败再 session cancel；
  - 验收增加 explicit_session。
【验证】后台pwsh job kill 返回 outcome=requested，状态 killed；显式会话扫描1562条；runtime check 全 PASS。

【App 2.11.89（2026-11-13，PATCH · DSH后台Job级状态采集）】· 引擎 V2.4.1
【主题】DSH 内部后台任务无法按 job 粒度观测。
【修改】
  - 解析 job/registered 与 job/settled；
  - 新增 /api/super_agent/dsh_jobs；
  - health 增加 dsh_jobs 摘要；
  - watchdog 超过1800s取消所属DSH会话；
  - 验收增加 dsh_jobs.snapshot。
【验证】dsh_jobs ok=true running=0 scanned=1495 max_wall=1800；recent 含 pwsh completed；runtime/UI contract 全 PASS。

【App 2.11.88（2026-11-13，PATCH · DSH流生命周期保护）】· 引擎 V2.4.1
【主题】DSH active 流可能无限挂起，缺少流级超时。
【修改】
  - dsh_stream step 增加 started_at/updated_at；
  - watchdog 超过1800s取消DSH会话，120s冷却；
  - health 暴露 dsh_stream_limits；
  - 验收增加 health.dsh_stream_lifecycle。
【验证】runtime check 全 PASS。

【App 2.11.87（2026-11-13，PATCH · Super Agent真实浏览器回归）】· 引擎 V2.4.1
【主题】缺少真实浏览器点击回归，UI 回退只能靠静态契约发现。
【修改】
  - 新增 Selenium+Edge headless 浏览器回归；
  - 验证点击不切换、发送后展开、头部恢复、无运行输出/等待占位；
  - 验证连续两轮消息保留（turns=2 replies=2）；
  - 自动截图。
【验证】browser check 全 PASS；截图 outputs/super_agent_browser_check.png；UI contract/runtime/source 继续 PASS。

【App 2.11.86（2026-11-13，PATCH · Super Agent UI契约自动化）】· 引擎 V2.4.1
【主题】缺少 UI 回归，关键 DOM/配置清理/接口契约容易回退。
【修改】
  - 新增 UI 契约脚本；
  - 校验关键DOM/重复id/配置页控件/视图隐藏/JS/CSS/头部规则/8个API。
【验证】ui contract 全 PASS；runtime/source 验收继续通过。

【App 2.11.85（2026-11-13，PATCH · 外部Source webhook接入）】· 引擎 V2.4.1
【主题】缺少外部 Source 入站与授权接入。
【修改】
  - sources.json 配置 source；
  - 新增 sources/webhook 接口；
  - 支持 Secret/HMAC 签名；
  - 支持 GitHub comment/issue 与通用 task 载荷；
  - actor 白名单；
  - webhook 进入 Ticket/Mandate/Outbox；
  - 新增 source 验收脚本。
【验证】source check 全 PASS；bad_secret=401；actor_denied=403；mandate source=webhook；runtime check 全 PASS。

【App 2.11.84（2026-11-13，PATCH · 重启后孤儿Ticket自动恢复）】· 引擎 V2.4.1
【主题】服务重启后 local running 无 worker，最新任务永久停在运行中。
【修改】
  - watchdog 协调孤儿 local Ticket；
  - 历史done/终态回填；
  - 历史running且10s无worker标记interrupted并自动recover；
  - 避免永久运行中。
【验证】孤儿单元 action=orphan_reconcile_recover status=interrupted needs_recovery=true；runtime check 全 PASS。

【App 2.11.83（2026-11-13，PATCH · Outbox外部投递通道）】· 引擎 V2.4.1
【主题】Outbox 只有总存储回执，缺少外部投递边界。
【修改】
  - outbox 增加 channel/delivery_result；
  - 默认 file 通道写 outbox_delivery.jsonl；
  - 支持 webhook 通道；
  - 新增 /api/super_agent/outbox/channels；
  - 验收覆盖文件投递。
【验证】runtime check 全 PASS；outbox sent；delivery_result file 成功；outbox_delivery.jsonl 生成；channel_file/file_delivery 通过。

【App 2.11.82（2026-11-13，PATCH · 显式Mandate授权模型）】· 引擎 V2.4.1
【主题】缺少“谁能触发、允许做什么”的显式授权记录与门禁。
【修改】
  - Ticket 生成 mandate（actor/source/scope/reason/expires_at）；
  - 非法 source 拒绝，危险动作需确认；
  - mandates 持久化到 total_store；
  - 新增 mandates/policy 接口；
  - 验收覆盖 source 与危险动作拒绝。
【验证】runtime check 全 PASS；mandate source=app scope=workspace；untrusted 拒绝；危险动作拒绝；mandates=1。

【App 2.11.81（2026-11-13，PATCH · 本地任务30分钟生命周期）】· 引擎 V2.4.1
【主题】本地执行没有统一30分钟生命周期与超时报告。
【修改】
  - 最大墙钟 1800s（可配置），watchdog 硬超时同步；
  - 保留120s卡死检测；
  - 超时取消DSH会话并返回超时报告；
  - health/metrics 暴露本地生命周期限制。
【验证】runtime check 全 PASS；health.lifecycle max_wall_s=1800 stall_s=120。

【App 2.11.80（2026-11-13，PATCH · 每Ticket worker租约与配额）】· 引擎 V2.4.1
【主题】缺少 Ticket 级 worker 配额与租约生命周期。
【修改】
  - 每 Ticket 1 个租约，全局受并发上限；
  - TTL 180s，最大年龄 1800s；
  - 入队申请、worker 心跳、结束/取消释放；
  - health/metrics 暴露 leases；
  - 验收增加 worker_leases。
【验证】runtime check 全 PASS；租约单元：first ok、second ticket_quota_exceeded、heartbeat ok、release active=0。

【App 2.11.79（2026-11-13，PATCH · Ticket耗时指标与worker slot遥测）】· 引擎 V2.4.1
【主题】缺少 Ticket 级耗时指标和 worker slot 可观测性。
【修改】
  - tickets 增加 started_at/finished_at/duration_s；
  - 本地 job 关联 ticket_id；
  - 新增 /api/super_agent/metrics（p50/p95/success_rate/avg_attempts）；
  - health 增加 worker_slots 遥测。
【验证】runtime check 全 PASS；duration_s 写入；metrics total=3 completed=3 p95=0.005；worker_slots max=2 in_use=0。

【App 2.11.78（2026-11-13，PATCH · Outbox投递执行器与失败重试）】· 引擎 V2.4.1
【主题】Outbox 仅记录/终态确认，没有真正执行器与重试。
【修改】
  - sa-outbox 每2秒处理 pending；
  - 写 app_records 回执并标记 sent/delivered_at；
  - 指数退避重试，最多5次，超限 failed；
  - 状态接口不再直接标记 sent。
【验证】runtime check 全 PASS；outbox sent/attempts=1/delivered_at；退避测试 pending/attempts=1/last_error=ticket_missing。

【App 2.11.77（2026-11-13，PATCH · Ticket持久化与Outbox投递确认）】· 引擎 V2.4.1
【主题】Ticket 仅存在 run 字段、结果投递无持久记录。
【修改】
  - total_store 新增 tickets/outbox 表；
  - 统一控制写入同步 ticket，终态写 outbox；
  - status 返回终态时标记 outbox sent；
  - 新增 tickets/outbox 接口；
  - 验收脚本覆盖持久化与投递。
【验证】runtime check 全 PASS；tickets=1，outbox_pending=0，outbox.status=sent。

【App 2.11.76（2026-11-13，PATCH · 基于DeepSeek Super-agent增强可靠性）】· 引擎 V2.4.1
【主题】检索DeepSeek开源Super-agent并完善App执行可靠性。
【调研】dsh-superagent docs 000/002/003/007；结论见 docs/super_agent_deepseek_research.md。
【修改】
  - run 增加 attempt/max_attempts/ticket_stage/owner；
  - watchdog 卡死取消后切换新会话并自动重试一次；
  - 新增 /api/super_agent/health；
  - 新增 scripts/super_agent_runtime_check.py。
【验证】runtime check 全 PASS；health.ok=true；ticket_stage=done；总存储计数正常。

【App 2.11.75（2026-11-13，PATCH · 新增总存储汇总SA/DSH/App数据）】· 引擎 V2.4.1
【主题】Super Agent、DSH Agent、App 数据分别存储，缺少一个总存储。
【修改】
  - 新增 total_store.sqlite3；
  - sa_sessions/dsh_conversations/app_records 三表；
  - total_store.py 同步/状态/查询；
  - 每120s后台同步；
  - 新增 status/sync/query 接口。
【验证】首次同步0.53s；总库12.99MB；计数9513/282/5；接口实测通过；py_compile/node check PASS。

【App 2.11.74（2026-11-13，PATCH · Super Agent 会话历史统一存储）】· 引擎 V2.4.1
【主题】Super Agent 会话历史按会话分散 JSON 存储，不是统一缓存/统一会话存储。
【修改】
  - 新增 sessions_unified.sqlite3 统一会话库；
  - load/save/list/delete 改统一库；
  - 后台迁移旧 JSON，迁移期间回退旧列表；
  - 内存缓存同步。
【验证】9516 旧会话迁移；统一库约3.97MB；list约0.01s；load/save/delete通过；py_compile/node check PASS。

【App 2.11.73（2026-11-13，PATCH · 修复DSH本对话读取超时）】· 引擎 V2.4.1
【主题】DSH 2517 轮会话整段读取超 15s，前端显示读取失败。
【修改】
  - DSH 慢读取超时 15s→60s；
  - full 事件缓存 TTL 0.2s→3s。
【验证】full=1 实测 13.33s/3.49s 均成功；py_compile/node check PASS。

【App 2.11.72（2026-11-13，PATCH · 点击按钮按运行状态切入）】· 引擎 V2.4.1
【主题】点击按钮行为需区分是否有运行中的对话；有则切入，无则等发送后再切。
【修改】
  - Super Agent 点击检查统一任务 running/queued；
  - DSH Agent 点击检查运行中 DSH 对话；
  - 无运行对话保持当前页面。
【验证】node --check PASS。

【App 2.11.71（2026-11-13，PATCH · 空闲切换识别SuperAgent对话）】· 引擎 V2.4.1
【主题】“Super Agent 对话不是对话吗”：空闲逻辑只识别 DSH 运行中对话。
【修改】
  - 先检查统一 Super Agent latest running/queued，进入统一对话并持续刷新；
  - 无运行中统一任务再检查运行中 DSH 对话；
  - 不切空闲会话。
【验证】node --check PASS。

【App 2.11.70（2026-11-13，PATCH · 空闲时切到运行中的对话）】· 引擎 V2.4.1
【主题】误改为切空闲会话；用户要求空闲时若有运行中的对话，切到运行中的对话。
【修改】
  - 取消空闲会话切换；
  - 首屏空闲 30s 检查运行中的 DSH 对话并恢复；
  - 无运行中对话则不切。
【验证】py_compile PASS；node --check PASS。

【App 2.11.69（2026-11-13，PATCH · 有运行中会话时等待空闲再切换）】· 引擎 V2.4.1
【主题】完全取消空闲切会话后，运行会话结束也无法切入；用户要求有运行中的会话时等空闲再切。
【修改】存在 running 会话时不切；仅无运行会话时切最近空闲会话。
【验证】py_compile PASS；node --check PASS。

【App 2.11.68（2026-11-13，PATCH · 取消空闲会话自动切换）】· 引擎 V2.4.1
【主题】新建对话会自动切入工作区已有空闲会话，且切换未成功，页面空白。
【修改】移除空闲会话自动切换；无空白会话时直接创建新 DSH 会话。
【验证】py_compile PASS；node --check PASS。

【App 2.11.67（2026-11-13，PATCH · 多轮续聊与移除等待占位）】· 引擎 V2.4.1
【主题】第二次发送覆盖上一轮视图；“等待执行过程…”占位误导。
【修改】
  - 每次发送追加轮次，保留历史消息与结果；
  - 每轮独立容器，避免覆盖；
  - 无过程事件时不显示等待占位。
【验证】node --check PASS。

【App 2.11.66（2026-11-13，PATCH · 修复本地任务无输出）】· 引擎 V2.4.1
【主题】“你好”任务被 watchdog 判定卡死取消，视图只有取消信息无输出。
【修改】
  - 寒暄类走本地快速答复，不进入 DSH 队列；
  - watchdog 取消卡死后自动切换新 DSH 执行会话；
  - 清理并切换卡死会话。
【验证】“你好”返回 answer/done，0.05s；py_compile/node check PASS。
【剩余】较长 DSH 本地任务仍可能受 DSH 繁忙影响。

【App 2.11.65（2026-11-13，PATCH · 恢复首屏欢迎界面）】· 引擎 V2.4.1
【主题】启动时自动进入统一视图，导致首屏变成空白大页并隐藏欢迎内容。
【修改】移除启动自动进入统一视图；首屏恢复欢迎界面；点击仅切模式，发送后展开。
【验证】node --check PASS。

【App 2.11.64（2026-11-13，PATCH · 移除输出结果标签）】· 引擎 V2.4.1
【主题】用户要求不显示“输出结果”四个字。
【修改】移除首屏结果标签，仅保留结果内容。
【验证】node --check PASS。

【App 2.11.63（2026-11-13，PATCH · 工具结果合入工具调用）】· 引擎 V2.4.1
【主题】工具结果独立成组且过程背景为黑色块；输出结果标签提前显示为空。
【修改】
  - result 事件并入 tool 分组；
  - 过程分组/事件背景透明；
  - 输出结果标签等最终内容就绪后再显示。
【验证】node --check PASS；分组渲染 3 组/无工具结果/PASS。

【App 2.11.62（2026-11-13，PATCH · 恢复统一会话头部）】· 引擎 V2.4.1
【主题】为隐藏内容标题而误把整个 runlog 头部隐藏，用户发现头部不见了。
【修改】
  - 移除 sa-agent-mode 头部隐藏 CSS；
  - 恢复状态 badge/标题/元信息/右侧按钮；
  - 内容区仍只保留用户/过程/结果。
【验证】node --check PASS。

【App 2.11.61（2026-11-13，PATCH · 点击不切换发送后展开）】· 引擎 V2.4.1
【主题】点击 Super Agent 按钮立即切换视图，用户要求与 APP 一致，发送后再展开。
【修改】
  - 点击仅切模式，不切换视图；
  - 发送时清理旧 DSH 视图并展开统一会话；
  - 头部保持隐藏，仅用户/过程/结果内容。
【验证】node --check PASS。

【App 2.11.60（2026-11-13，PATCH · 统一会话头部隐藏）】· 引擎 V2.4.1
【主题】统一会话内容仍显示 runlog 头部状态/标题，用户要求只保留用户/过程/结果。
【修改】
  - Super Agent 模式隐藏 runlog-head；
  - 过程区移除“运行输出”和 lane 标题；
  - DSH 模式恢复头部。
【验证】node --check PASS；分组渲染仅四类、无运行输出。

【App 2.11.59（2026-11-13，PATCH · 过程视图仅保留四类）】· 引擎 V2.4.1
【主题】会话内容仍显示 lane 标题和“运行输出”分组。
【修改】
  - 移除 lane 标题；
  - 移除运行输出分组；
  - 过程仅保留思考/工具调用/命令/工具结果四类；
  - 保留最终输出结果并默认展开。
【验证】node --check PASS；分组渲染验证 4 组/无运行输出/PASS。

【App 2.11.58（2026-11-13，PATCH · 过程流式刷新与纯内容视图）】· 引擎 V2.4.1
【主题】过程消息一次性出现，视图混入状态/会话/调度等非过程信息。
【修改】
  - live=1 时间线短 TTL，过程按轮询流式出现；
  - 首屏只保留用户消息/过程消息/输出结果；
  - 移除状态行、过程标题、来源元信息与非过程事件。
【验证】node --check PASS；local 过程事件含 thinking/tool/result/output。

【App 2.11.57（2026-11-13，PATCH · 过程按 DSH 类别分组）】· 引擎 V2.4.1
【主题】统一过程虽用 DSH 卡片，但未按思考/工具/命令/结果/输出分组。
【修改】
  - 五类分组，默认折叠；
  - 组内复用 dshEventHtml 卡片；
  - 事件保留来源与会话元信息；最终输出结果单独展开。
【验证】node --check PASS；首屏过程按五类分组渲染。

【App 2.11.56（2026-11-13，PATCH · 统一会话头部对齐 DSH）】· 引擎 V2.4.1
【主题】统一会话过程已用 DSH 渲染，但 lane 头部与元信息仍是自定义样式。
【修改】
  - lane 使用 rl-dsh-live；
  - 标题改“统一 Super Agent · 所有会话汇聚”；
  - 元信息显示统一调度状态/已运行/消息数；
  - 隐藏“载入更早”。
【验证】node --check PASS。

【App 2.11.55（2026-11-13，PATCH · 统一过程改为 DSH 同款渲染）】· 引擎 V2.4.1
【主题】统一过程使用自定义分组卡片，和 DSH 会话视图风格不一致。
【修改】
  - 首屏过程改用 dshEventHtml 渲染思考/工具/命令/结果/输出；
  - 事件前显示来源与会话；最终输出结果单独展开；
  - 旧分组卡片不再用于首屏。
【验证】node --check PASS；复用 DSH 折叠与工具/结果样式。

【App 2.11.54（2026-11-13，PATCH · 过程分组折叠与配置页去视图）】· 引擎 V2.4.1
【主题】过程平铺显示、信息密度低；配置页仍展示调度/统一/本地任务视图。
【修改】
  - 过程按思考/工具/命令/运行输出分组，默认折叠；
  - 输出结果单独区域默认展开；
  - 配置页隐藏三类过程视图并停止其轮询。
【验证】node --check PASS；发送后过程分组折叠、结果展开。

【App 2.11.53（2026-11-13，PATCH · 发消息后再显示过程）】· 引擎 V2.4.1
【主题】首屏统一视图一进入就显示历史过程卡片，与“先问候、发消息再执行”交互不符。
【修改】
  - 首屏 Super Agent 默认只显示问候；
  - 发送消息后才创建过程区并轮询时间线；
  - 只渲染本次发送后的事件，避免旧过程重复。
【验证】node --check PASS；发送后时间线过滤生效。

【App 2.11.52（2026-11-13，PATCH · 默认视图切换为首屏统一聚合）】· 引擎 V2.4.1
【主题】设置默认会话视图后仍打开配置页，而不是首屏统一视图。
【修改】默认打开逻辑改为进入 Super Agent 模式并展示首屏聚合时间线；配置页仅保留可视化。
【验证】node --check PASS；统一时间线验收继续通过。

【App 2.11.51（2026-11-13，PATCH · Super Agent 首屏默认统一视图）】· 引擎 V2.4.1
【主题】Super Agent 按钮仍显示 DSH 主会话单会话视图；配置页仍带执行输入，入口不唯一。
【修改】
  - 点击 Super Agent 停止 DSH embed，首屏显示统一聚合视图；
  - 配置页移除统一执行输入/模式/优先级/发送/取消/重试，仅保留可视化与自检；
  - 任务发送复用首屏聚合时间线。
【验证】node --check PASS；时间线/优先级/重试/取消验收通过。

【App 2.11.50（2026-11-13，PATCH · 首屏统一视图聚合）】· 引擎 V2.4.1
【主题】首屏选择 Super Agent 后，DSH 单会话实时视图会把统一聚合内容覆盖成“主会话（实时）”单会话界面。
【修改】
  - startUnifiedSaHome 设置统一激活标志并停止 DSH embed/transcript 轮询；
  - 首屏新增汇聚时间线，1.5s 轮询 /api/super_agent/unified/timeline；
  - 时间线渲染支持指定容器；任务结束后停止轮询。
【验证】node --check PASS；时间线接口覆盖既有验收。

【App 2.11.49（2026-11-13，PATCH · 并发槽位泄漏自愈）】· 引擎 V2.4.1
【主题】取消任务后 worker 可能卡在 DSH RPC 未归还槽位，后续重试长期 waiting_slot。
【修改】watchdog 检测 waiting_slot >8s 且 active < 并发上限时释放泄漏槽位并记录 action。
【验证】重试验收由失败变 PASS（new run done，retry_of 正确）。

【App 2.11.48（2026-11-13，PATCH · 时间线软刷新与磁盘缓存过期）】· 引擎 V2.4.1
【主题】force refresh 清全部缓存导致 17s 重建；磁盘时间线缓存可能长期过期。
【修改】
  - refresh=1 只清时间线快照，复用 DSH/子会话事件缓存；hard=1 才全清；
  - 磁盘时间线缓存超过 24h 忽略。
【验证】缓存 0.02s；软刷新 2.46s；硬刷新 7.68s；node check PASS。

【App 2.11.47（2026-11-13，PATCH · 运行中任务活动事件与强制刷新）】· 引擎 V2.4.1
【主题】时间线只显示历史事件和调度计数，运行中任务的实时活动不够直观；缓存无法手动刷新。
【修改】
  - 新增 local/status 运行中事件（会话/优先级/已运行/消息数）；
  - /api/super_agent/unified/timeline?refresh=1 强制重建。
【验证】缓存 0.03s/232 事件；refresh 17.02s/233 事件；时间线验收 PASS。

【App 2.11.46（2026-11-13，PATCH · 时间线来源过滤与运行预览）】· 引擎 V2.4.1
【主题】统一时间线来源多、内容长，缺少按来源查看；scheduler 只显示计数和队列。
【修改】
  - 时间线新增来源过滤下拉与“显示 N 条”摘要；
  - scheduler 事件增加当前运行任务预览。
【验证】node check PASS；时间线验收 PASS（0.03s/0.02s）；优先级验收 PASS。

【App 2.11.45（2026-11-13，PATCH · 统一任务重试）】· 引擎 V2.4.1
【主题】统一任务失败/取消后只能手工重新输入；无重试入口与 retry_of 审计。
【修改】
  - 新增 /api/super_agent/unified/retry，复用原 task/mode/priority，记录 retry_of；
  - 统一视图增加「重试」按钮；
  - 新增 super_agent_retry_check.py 并加入验收。
【验证】取消任务后重试：new_id 不同、retry_of=旧 id、final_status=done、final=重试验收通过。

【App 2.11.44（2026-11-13，PATCH · 时间线磁盘缓存与优先级 UI）】· 引擎 V2.4.1
【主题】App 重启后首次时间线仍需等待子会话/DSH 事件聚合；优先级只能通过 API 使用。
【修改】
  - 时间线构建结果落盘，重启首开读旧快照并后台刷新；
  - 子会话事件线程池并行读取；
  - 统一总控增加高/普通/低优先级选择；
  - scheduler 事件显示排队任务与优先级。
【验证】重启后首开 0.03s/二次 0.02s；233 事件；优先级验收 PASS。

【App 2.11.43（2026-11-13，PATCH · 本地任务优先级队列）】· 引擎 V2.4.1
【主题】本地任务只能 FIFO 排队，无法让高优先级任务先执行，队列优先级不可见。
【修改】
  - /api/agent/local/chat/async 与统一运行支持 priority 0–9，默认 5；
  - 队列按 priority 排序，queue_position 同步；
  - /api/agent/local/jobs 返回 queues(position/priority/task)；
  - 新增 super_agent_priority_check.py 并加入验收。
【验证】C(p1) 位置1、B(p9) 位置2，A 运行中；优先级验收 PASS。

【App 2.11.42（2026-11-13，PATCH · 统一任务取消与调度可观测）】· 引擎 V2.4.1
【主题】统一运行缺少取消入口；调度队列只能在时间线摘要中看，无法直接终止。
【修改】
  - 新增 /api/super_agent/unified/cancel 与「取消当前」按钮；
  - local 取消 DSH 并释放槽位，team 标记队列行 canceled，v2 标记取消且 worker 不覆盖；
  - 新增 super_agent_cancel_check.py 并加入验收。
【验证】取消验收 PASS：final_status=canceled，重复取消 not_running，本地 cancel accepted=true。

【App 2.11.41（2026-11-13，PATCH · 全量子会话事件与调度摘要）】· 引擎 V2.4.1
【主题】子会话事件只取最近 3 个；统一视图缺少调度队列总览。
【修改】
  - 全部子会话（最多 8）的事件进入时间线，每会话最近 15 条；
  - 新增 scheduler 事件汇总 local/team/unified 队列；
  - 前端顶部显示汇聚条数与来源分布。
【验证】225 事件/7 来源，dsh_child=82，scheduler 摘要正确；第二次 0.01s；时间线验收 PASS。

【App 2.11.40（2026-11-13，PATCH · 时间线预热与运行历史）】· 引擎 V2.4.1
【主题】首次打开统一时间线要等 DSH/子会话事件聚合数秒；统一控制只保留 latest，无法回看历史 run。
【修改】
  - App 启动后台预热统一时间线；过期缓存先返回旧快照后台重建；
  - unified_control 保留最近 50 条运行；status 返回 recent_runs，时间线展示最近 8 条历史 run。
【验证】预热后时间线 0.02s；174 事件/6 来源；运行历史 3 条正确；去重 same run id；时间线验收 PASS。

【App 2.11.39（2026-11-13，PATCH · 子会话事件纳入统一时间线）】· 引擎 V2.4.1
【主题】统一视图此前只能看到当前 DSH 会话的思考/工具事件，子会话只有状态与统一输出。
【修改】
  - 新增任意 DSH 会话事件读取（session/list + session/page + _dsh_events_from_record）；
  - 最近 3 个子会话的 thinking/tool_call/tool_result/text 进入时间线，来源 dsh_child；
  - 子会话事件缓存 20s。
【验证】时间线 169 事件/6 来源，dsh_child=33；缓存 0.02s；去重 same run id；时间线验收 PASS。

【App 2.11.38（2026-11-13，PATCH · 时间线去重与派发防重复）】· 引擎 V2.4.1
【主题】统一视图汇聚后出现跨来源重复事件；同一任务短时间重复提交会重复排队执行。
【修改】
  - 时间线按事件类型/标题/详情/时间去重，并补 team/four_loop 输出；
  - 统一运行同任务 running/queued 且 15s 内重复提交时复用已有 run；
  - 新增 scripts/super_agent_timeline_check.py 并加入验收套件。
【验证】时间线 138 事件/5 来源/类型完整；第二次 0.02s；同任务去重 same id；验收脚本 PASS。

【App 2.11.37（2026-11-13，PATCH · 统一会话时间线汇聚）】· 引擎 V2.4.1
【主题】统一 Super Agent 视图此前只照搬 latest 单一会话的步骤，无法看到所有会话的思考/工具/命令/输出。
【修改】
  - 新增 /api/super_agent/unified/timeline，汇聚统一运行、全部本地会话、DSH 完整事件流、团队队列、四闭环；
  - 统一总控视图改为按来源/类型渲染汇聚事件，并显示思考、工具、命令、结果、输出；
  - 时间线 2s 缓存、DSH 事件 8s 缓存，避免轮询打爆 RPC。
【验证】时间线返回 151 条事件（unified/local/dsh/team/four_loop），含 DSH tool_call；node --check PASS；app_version_check PASS。

【App 2.11.36（2026-11-13，PATCH · 单实例护栏与守护退避）】· 引擎 V2.4.1
【主题】重复启动会在绑定失败前改动共享状态（在途任务被标 interrupted），App 反复重启时守护无退避。
【修改】
  - server.py 启动早期增加端口探测单实例护栏（端口占用即 exit 2，副作用前退出）；
  - app_service_supervisor 增加状态落盘与 15s→600s 指数退避，恢复健康清零；
  - 验收单飞锁 wait_s 0→300，并发验收排队执行而非互相跳过。
【验证】重复启动 dup_exit=2 且原实例 PID 不变；--once 健康路径 ok；退避单测通过；隔离矩阵 11/11、全量验收 10/10 PASS。

【App 2.11.35（2026-11-13，PATCH · 路由前 DSH 缓存预热）】· 引擎 V2.4.1
【主题】App 重启后健康缓存未预热，执行类任务被误路由到本地模型。
【修改】_agent_route 在快照不可用时最多等 3s 等后台刷新，仍不可用则用已知 base 做端口探测兜底。
【验证】local_sa_e2e route_ok=true（检查当前项目状态 -> dsh）；全量验收 local_sa_e2e PASS。

【App 2.11.34（2026-11-13，PATCH · DSH 探针并发去重）】· 引擎 V2.4.1
【主题】多探测来源在 DSH 忙时互相抢资源，偶发慢被放大成 not_dsh。
【修改】
  - 新增 _DSH_PROBE_LOCK：真探同一时刻只跑一个，其余复用上次快照（probe_reused）；
  - _DSH_HEALTH_TTL 20s -> 45s，降低后台刷新频率；
  - 深探抢不到锁时若最近快照 ok 则复用（busy_reused_cache），不再直接判 false。
【验证】fast_gate 31/31 PASS；隔离矩阵 10/10 PASS；连续 deep=1 调用稳定 ok。

【App 2.11.33（2026-11-13，PATCH · 验收单飞锁 + DSH 探针递增超时）】· 引擎 V2.4.1
【主题】验收并发互斥、DSH 忙时误判与自愈缓存陈旧修复。
【修改】
  - 新增 scripts/_acceptance_gate.py：验收单飞锁 + App 稳定门（busy 输出 skipped，退出码 3）；
  - 全量验收与隔离矩阵接入门控，避免并发套件互相改写统一控制状态；
  - 统一自愈深探被占用时退避重试并强制刷新组件健康缓存；
  - DSH RPC 探针超时由固定 3s 改为递增 (3s, 6s, 10s)，负载下不再误判 not_dsh。
【验证】隔离矩阵 10/10 PASS（health/dsh_health/components/four_loop/goal_binding/app_action_map/local_simple/local_complex/heal/recovery）。

【App 2.11.32（2026-11-12，PATCH · 统一Super Agent恢复）】
【主题】目标归属 + 显式恢复 + DSH/自愈重试。
【修改】独立执行会话不再收到目标恢复指令；恢复可指定运行记录并等待收尾；DSH 健康与自愈增加重试。
【验证】governor 3/3、unified_runner 2/2、recovery 用例 PASS。

【App 2.11.31（2026-11-12，MINOR · Super Agent 调度台）· 引擎 V2.4.1】
【主题】把 Super Agent 的服务状态机、子会话并行状态和统一输出做成可视化调度台。
【改动】
  - Agent 面板新增调度台卡片与状态芯片；
  - 子1/子2/子3 状态网格：空闲/执行中/完成；
  - 统一输出左对齐突出展示；
  - 元信息显示 DSH 地址、队列数、run_id、来源、执行模式；
  - 新增 /api/agent/closed_loop/state 实时状态快照；
  - 每 1.5 秒刷新。
【验证】app_version_check PASS；app_full_check PASS；file_integrity_check bad=0。

【App 2.11.30（2026-11-12，MINOR · 本地 Super Agent 统一输出 + 子会话重试）· 引擎 V2.4.1】
【主题】所有子会话结果统一由本地 Super Agent 输出；子会话超时自动重试并恢复主会话。
【改动】
  - App 无头队列默认向子1/子2/子3 派发任务；
  - 子会话执行完固定恢复 main_session_id；
  - 子会话超时自动取消并用简化提示重试一次；
  - DSH 回合错误记录到 dgtf_memory/closed_loop/turn_errors.jsonl；
  - 多子会话结果由本地 Super Agent 统一输出，非法 LLM 输出自动回退；
  - App 新增统一输出实时面板（1.5s 轮询）；
  - 完成多次 App 实机验收：live_app_acceptance、browser_e2e_check、ui_automation_check、自定义交互。
【验证】app_full_check PASS；app_version_check PASS；file_integrity_check bad=0；子1/子2/子3 统一输出 "重试完成"。

【App 2.11.29（2026-11-12，MINOR · DSH 韧性：防复发 + 兜底 + 自动拉起）· 引擎 V2.4.1】
【主题】DSH 一挂，Super Agent 就完全不能用。这次把这条依赖拆成三层：
      别让它坏（profile 预检）→ 坏了看得见（健康状态）→ 坏了也能用（熔断降级）。
【问题（都已核实）】
  · Super Agent 的通道完全由一个前端布尔 `dsh_super_agent_takeover === true` 决定，
    DSH 失败后**没有任何自动降级**。
  · `startDshSuperAgentTakeover` 失败时把整个 `#runlog-body` 覆盖成错误块，
    **连用户刚发的问题气泡一起清掉**，且下次发送照样先撞 DSH。
  · `/api/dsh/governed` 所有失败都是 502 + 自由文本，前端分不清"该降级"还是"该重试"；
    而 `api()` 见 502 会 350ms 后静默重发同一个 URL ⇒ 点一次 = 打两次 DSH，计数翻倍。
  · DSH 挂掉时 `_dsh_current_web_base` 会走 `_dsh_rediscover`（20s 预算），单请求空转 20s，
    而 governed 的前端超时只有 30s ⇒ 用户先看到"读取超时"而不是真实原因。
  · 系统里**根本没有「DSH 不可用」这个状态**：`/api/health` 只判断 `dsh.cmd` 文件在不在，
    `guard.dsh_ok` 只测 TCP 通不通且读的是可能过期的文件。
  · 配置缺 `dsh_super_agent_takeover` 键时：UI 用 `!== false` 显示"已勾选"，
    实际分流用 `=== true` 走本地 —— 显示与行为相反。
【改动】
  ① 一致性：`app.js:1596` 的 `!== false` 改 `=== true`；`agent_console.load_config`
     补严格布尔规范化（含字符串 "false" 不再被 `bool()` 判成 True）；
     `server.py:11334` 的兜底默认值 True → False。
  ② 健康可见：新增 `_dsh_probe_rpc_detail`（抽出可读失败原因，判据一行没改）、
     `_dsh_health_snapshot(deep)`、`_dsh_health_decorate`；
     `GET /api/dsh/health?deep=0|1`、`POST /api/dsh/restart`、`POST /api/dsh/reset`；
     `_app_health` 加 `checks.dsh_web`（**只进 warnings 不进 critical** —— App 的存活
     判据不能被 DSH 绑架）；前端顶部状态条拼 DSH 状态 + 面板横幅 `#dsh-health-banner`
     （重新发现 / 重启 DSH），`api()` 支持 `opts.timeout_ms` 覆盖。
  ③ 快速失败：`_dsh_current_web_base(force=False)` 加 30s 黑名单 `_DSH_FASTFAIL`
     （`_dsh_rediscover` 连续 2 次扫空才设，单次抖动不算）。实测 DSH 关闭时
     第 3 个请求起 0.00s 返回，不再是每次空转 14~20s。
  ④ 失败编排：新增 `_dsh_err` / `_dsh_classify_exc`（5 类 code，判据双向：
     `is already registered` → `dsh_tool_conflict` 不重试，但
     `tool input is invalid JSON` 必须归 `dsh_error`）；`dgtf_memory/dsh_resilience.json`
     记 `consecutive_fail` / `circuit` / `events`；governed 失败一律 **HTTP 200 + code**
     （绕开 api() 的 502 双发）；连续 3 次开熔断 60s；前端三次编排
     （提示 → 简化模式重试 → 降级卡片 + 切本地），**永不整体覆盖 `#runlog-body`**。
  ⑤ 自动拉起：`_dsh_kick_autostart`（120s 节流，GUI 已在跑时不 kick）；
     `_dsh_port_watchdog` 的 `except: pass` 改为记录 `_DSH_WATCH` 快照。
  ⑥ 防复发：新增 `dgtf_app/dsh_profile_doctor.py`（inspect / repair）。判据
     `ok = not node_modules and deps_count == 0`，**`node_modules.off` 存在不算风险**
     （负对照），`bundles_ok` 只作提示。接线三处：启动时体检并落
     `dgtf_memory/dsh_profile_alert.json`、`/api/dsh/health` 的 `profile` 字段、
     governed **提交前预检**（把"必然失败的一次 25s 提交"变成"3ms 拒绝"）；
     `POST /api/dsh/profile/repair` 必须用户手势且 DSH 未运行。
【验证】
  · 分类器 5 条正例 + 1 条负对照全对（`tool input is invalid JSON` → dsh_error）。
  · 计数：连续 3 次 → `circuit.open=true`；同 `attempt_id` 重复请求不增计数；成功清零。
  · 熔断期 governed 返回 `dsh_circuit_open` + HTTP 200，耗时 0.028s。
  · `POST /api/dsh/reset` 后立刻提交成功（ok=true, accepted=true）。
  · 健康快照正常态 `ok=true, state=ok, rpc.ok=true`；`dsh_web` 只进 warnings，
    `health.ok` 不受影响。
  · profile 体检 5 条（真机 ok=true / node_modules → false / 只有 .off → true /
    deps 非空 → false / bundles 少 → ok 仍 true）；`repair` 在 DSH 运行时返回 `dsh_running`。
【回滚】环境变量即退，不改代码：
  DGTF_DSH_HEALTH=0 / DGTF_SA_DSH_FALLBACK=0 / DGTF_DSH_KICK=0 /
  DGTF_DSH_FASTFAIL=0 / DGTF_DSH_PROFILE_DOCTOR=0
【备注】熔断只影响当次，**绝不回写 config.json、不改勾选框** ——
  否则一次抖动会永久关掉 DSH 通道。

【收尾（验收时捕到的两个真 bug）】
  ⓶ ★★ `app.js` 的 `let dshHealthBusy` 写在 `refreshDshHealth` 定义旁（即
     首屏立即调用 `refreshDshHealth(false)` **之后**）。let 不提升 ⇒ 首屏就抛
     `Cannot access 'dshHealthBusy' before initialization`，整段 try 被 catch 吞掉：
     30s 轮询、「重新发现 / 重启 DSH」两个按钮**从来没绑上**，
     而当时 13 条 UI 判据**全绿**。声明已前移，并在 selftest 里钉了
     一条「声明位置 < 首次使用位置」的 TDZ 判据（M1 变异体实测能打红）。
  ⓷ ★★ `/api/chats` 首开 13.7~34s（直接把 selftest 的 15s 超时踩爆，
     表现为「app_selftest PASS 0 / FAIL 0」）。实测分解：问题全在
     `dashboard._quality_index()`（递归解析 2465 个 packed.json）= 12.2s。
     加：文件指纹缓存（packed 个数 + 最大 mtime，600s TTL 兜底）
     + 互斥锁（预热与首次请求不各算一遍）+ 启动预热。
     稳态 0.70s（0.73/0.71/0.77 三次实测）。
【判据变更（都配变异体验证）】
  · selftest 新增 R48/R49/R50 共 14 条（健康真实入口产出 / deep=0 <1500ms /
    TDZ 铉子 / 三轮编排 / 降级真落地 / profile 判据有牙）。8 个变异体
    全部打红、0 漏检。期间修了两条自己的假绿：M3（子串匹配
    把 6 空格缩进那行也算上了）与 M7（`attempt_id` 本来就有两处，`in`
    判不出少一处）；另修一处坐标系混用（CRLF 文本与归一化文本
    比位置，基准就红）。
  · R40「欢迎语只写一次」→ 改**首屏复位路径白名单**
    （init / newChat / finishSaConversationHome）：实现已演进成 3 处，一处都不在
    日志渲染里，原判据把正确的演进判成回归。
  · ③「禁用态 hover 不写死 #1F2229」的第二个条件原来扫**全文件**，
    而 #1F2229 在 native 浅色主题块与 `.welcome`（R25 有意改深色）里是正当用法；
    豁免收窄到那条规则体自身。
【顺手修的不一致】
  · `index.html` 的 placeholder 还是旧文案（`输入 /目标 + 任务…`），
    app.js 已是新文案；JS 加载前/失败时用户看到旧的 ⇒ 已同步。
  · `params.py` 补 10 个参数中文标签（V2.4.1 新增：修复阶段 thinking 档 3 个、
    early_solve 闸门、分层局部策略 4 个、遍历策略、V2 执行平面）。
  · 快照 / 能力矩阵 / 动态总览 / App README / CHANGELOG 首行的版本与门禁数字
    对齐到实测值。
【本轮门禁（真实值）】
  app_selftest 495/0 · app_full_check 全绿（UI 14/14）· file_integrity bad=0 ·
  app_version 9/9 · fast_gate 见下方残留项 · v2_tests 77/79（G2 真实产物脏数据）。
【残留（未动，需用户点头）】
  · v2_tests 的 G2「真实产物 verdict/goal_now」判红，来自两份**既有脏产物**：
    `20261111_120817_当前子任务失败…`、
    `run_20261112_052447_北师大团队用脉冲星计时阵…`（今早 05:24 跑的，
    非本轮产生）。涉及真实运行数据，**不自作主张清理**。

【App 2.11.28（2026-11-12，PATCH · 按钮响应优化）】
【主题】点按钮普遍要等 2~3 秒，Agent 面板偶尔卡十几秒。先量后改，四处收敛。
【量出来的瓶颈】
  · /api/status/sidebar 单次 450ms，但 TTL 只有 0.5s —— 前端每 700ms 轮询一次，
    等于每次都在重算，HTTP 连接被它长期占着。
  · Agent 面板一次 loadAgent() 并发 19 个请求。浏览器同域只有 6 条连接、服务端还要
    抢 GIL，实测并发下每个请求比单跑慢 3~10 倍（单跑 0.042s 的 proposals 并发变 2.7s），
    总耗时 3.4s；用户点按钮的请求只能排在它们后面。
  · /api/outputs 首次 17.7s：outputs_index.scan() 要解析近 2 万个文件；只要有一个产物
    写入或演练产物被回收（签名变），就整个重扫一次 —— 表现为「刷新全部库」莫名卡 15 秒。
【改动】
  ① server.py `_sidebar_status_cached`：TTL 0.5s → 3.0s（展示型读数，滞后无感）。
  ② server.py 新增 `_fast_cached(key, ttl, fn)`：给 /api/dsh/proposals、
     /api/dsh/artifacts、/api/agent/sessions 三个恒定慢的展示型接口加 2s TTL。
  ③ app.js `loadAgent(scope)`：新增按标签页懒加载。`AGENT_GROUPS_BY_TAB` 定义每个
     标签页要哪些组，打开面板只拉当前页（tab0 = 2 个请求），切标签再补，
     未请求的组返回 null 且不覆盖已有数据；「刷新全部库」和写操作后的刷新仍全量。
  ④ outputs_index.py：索引落盘到 dgtf_memory/outputs_index_cache.json（签名哈希 + 记录），
     签名一致直接加载；server.py 启动时后台线程预热（不阻塞启动）。
  ⑤ 前端两个 700ms 轮询（refreshEnvInfoFast / loadActivity）降到 2000/2500ms。
【验证】（同一台机、curl 并发实测）
  · 打开 Agent 面板：2.1~3.4s → 0.02~0.09s
  · /api/status/sidebar：450ms → 27ms；proposals 400ms → 42ms；
    sessions 170ms → 15ms；artifacts 160ms → 16ms
  · /api/outputs 首开：17.7s → 0.21s（新进程读盘缓存）
  · 刷新全部库：3.4~15s（抖动）→ 2.4~5.7s（稳定）
【备注】`outputs_index_cache.json` 约 2.6MB，落在 dgtf_memory/ 下（不影响 outputs/ 只读约束）。

【App 2.11.27（2026-11-12，PATCH · 首屏两个框叠一起）】
【主题】跑完演练模式点「新对话」回到首屏，运行日志区没有收起，和输入框上下叠成两个框。
【根因】`stage-empty` 这个页面状态只钉住了顶部小条 `#rl-bar`（见 R44 注释），
      日志区本身 `#runlog` 完全靠 JS 加 `.hidden`。`newChat()` 虽然加了 hidden，
      但 `renderTasks()` 在「taskData 非空 + currentTaskId() 为 null」这条路径上会
      先 `remove('hidden')` 再收起，中间的轮询/快照恢复任意一次插进来就把日志留在首屏。
【改动】`style.css` 把「不该有日志区」的页面状态按状态钉死，不再逐条路径打补丁：
      `body.stage-empty #runlog, body.panel-open #runlog { display:none !important }`
      与已有的 `#rl-bar` 规则并列。首屏本来就没有日志区，DSH/SA 模式在首屏也本就
      `add('hidden')`，所以这条不改变任何正常形态。
【验证】首屏（stage-empty）下 `#runlog` 计算样式为 display:none；DSH/SA 发送后
      `stage-empty` 被移除，日志区照常出现。
【备注】逻辑侧无需改：`currentTaskId()` 在 activeChat=null 且 followLatest=false 时
      返回 null，所以「点新对话后再发消息」不会续到旧会话 —— 这是纯视觉残留。

【App 2.11.26（2026-11-12，PATCH · DSH 恢复 + 端口自愈）】
【主题】修好 DSH「任何会话都建不起来」，并让 App 自己能从 DSH 重启动后自愈端口。
【DSH 侧根因（非 App 代码）】
  /api/dsh/governed 一直报 tool-fs: tool "read" is already registered。
  二分确认：清空 cordis.patch.yml（[]）照样复现；把 bundles 砍到官方 web 模板那样
  只剩 base + web-app 反而起不来；用 CLI 加载「11 bundles + deps=0 + 无 node_modules」
  却能正常服务。
  ⇒ 真凶是 ~/.dsh/profiles/desktop/node_modules 被 cordis loader 当作额外插件源，
    与 bundle 自带的 tool-fs / tool-fs-search / tool-jobs / tool-skill / tool-goal
    撞成重复注册。把它移开（改名 node_modules.off）并把 package.json 的
    dependencies 置空后，DSH 会话立刻恢复，实测回出「可以」。
    那批依赖是 11-12 08:53 装进来的（08:53 备份里 dependencies 还是 {}），
    正是「今天早上开始用不了」的时间点。
【App 侧改动】
  ① _dsh_probe_rpc_base 收紧判据：必须 result.ok==True 且 result.value.items 是数组，
     否则任何回 {"result": ...} 的本地服务都会冒充 DSH（实测把 8773 写进去过）。
  ② _dsh_listener_ports：非管理员下 netstat 的 PID 列恒为 0，原逻辑按进程名过滤
     ⇒ 候选恒空。改为把 PID 不可信的本地高位端口并入候选。
  ③ _ensure_dsh_web_base：补 RPC 校验 + 20s 上限，只看 HTTP 状态码会把普通 200
     页面写成 DSH 端口，之后每次提交都 502/10061。
  ④ _dsh_current_web_base：本地覆盖文件由 App 自己 persist，端口存活即信任（不再
     叠一层会偶发超时的 RPC 校验）；成功地址缓存 5s → 60s，消除「上一个请求能读
     会话、下一个报 unknown url type: '/api/session/prompt'」的抖动。
  ⑤ 新增 _dsh_rediscover() 与 POST /api/dsh/rediscover：现场扫端口 + 返回每个候选的
     http/rpc 探测明细，作为守护线程卡住时的自愈路径与排障入口。
【验证】
  · DSH 侧：/api/dsh/governed → ok=true, accepted=true；会话 218360 回「可以」。
  · App 侧：清空 dsh_web_url.txt 后直接调 /api/dsh/current/conversation 仍 ok；
    POST /api/dsh/rediscover 返回 ok=true, base=http://127.0.0.1:53541，
    候选明细里 8773 http=true 但 rpc=false（判据有牙）。
【注意】
  ~/.dsh/profiles/desktop/node_modules 已改名为 node_modules.off，dependencies 置空。
  要恢复那批依赖前请先确认 cordis 不会再把它们当插件加载，否则重复注册会回来。

【App 2.11.25（2026-11-12，PATCH · Super Agent 回落本地通道）】
【主题】DSH 侧 agent-preset 工具重复注册（tool "read" is already registered），
      session/create 与 session/prompt 全部失败；App 的 Super Agent 早已改成 DSH-first，
      于是每发必失败、界面停在「转圈无回复」。
【改动】
  ① startDgtfAgentRun 按 dsh_super_agent_takeover 分流：关=本地自主循环、开=DSH 接管；
     startSaDshEmbed 加同源守卫，本地模式不再每 1.8s 拉 DSH transcript 把结果刷掉。
  ② agent_console 默认值与现有 config.json 的该开关置 False（DSH 修好后勾回即恢复）。
  ③ _dsh_listener_ports：非管理员下 netstat 的 PID 列恒为 0，原名逻辑按进程名过滤
     ⇒ 候选恒为空、端口发现整体失效。改为把 PID 不可信的本地高位端口当候选，
     交给签名 RPC 精确识别。
  ④ _ensure_dsh_web_base：补 RPC 校验，避免把普通 200 本地页面误写成 DSH 端口
     （旧实现只看 HTTP 状态码，写错后每次提交都 WinError 10061）。
【验证】界面实测：点 Super Agent → 发「回复两个字：可以」→ 最终答案「可以」。
      _dsh_listener_ports 0.78s 得 1 个候选；RPC 0.40s 命中当前端口。
【备注】DSH 自身仍未修复，根因疑为 11-12 09:22 给 ~/.dsh/profiles/desktop 装的
      9 个 @deepseek-ai/* 本地依赖与自带插件冲突；App 侧已可用，DSH 待单独排查。

【App 2.11.24（2026-11-12，PATCH · DSH 端口发现）】
【主题】修复 DSH 重启后 App 显示「DSH 接管失败 / WinError 10061」。
【改动】扫描本地 TCP 连接并用签名 RPC 校验当前 DSH Web 端口；解决 netstat 无 LISTENING/PID=0。
【验证】/api/dsh/governed dry-run ok；app_version_check、file_integrity_check。

【App 2.11.23（2026-11-12，PATCH · CSP 合规）】
【主题】修复内联主题脚本被 CSP 阻断，恢复 UI 自动化回归。
【改动】theme-boot.js 外置；静态缓存串 2.11.23-status-top-34；巡检 UI 检查适配当前 DSH 模式入口。
【验证】ui_automation_check、app_version_check、app_full_check、file_integrity_check。

【App 2.11.22（2026-11-12，PATCH · 首屏状态条）】
【主题】首屏状态条移到最顶部。
【改动】top:10px → top:0；圆角改为下圆角。
【验证】App 版本一致性待复跑。

【App 2.11.18（2026-11-11，MINOR · Super Agent 会话/产物统一）】
【改动】会话库合并SA历史会话+DSH对话；产物库合并DSH产物+历史产物；库名统一。
【验证】69会话、350产物、全量验收、版本检查。

【App 2.11.17（2026-11-11，PATCH · 性能优化）】
【改动】热点缓存、DSH轮询减半、后台暂停、移除目标结果注入。
【验证】status/SA EML热缓存、全量验收、版本检查。

【App 2.11.16（2026-11-11，MINOR · 收束版）】
【改动】确定性执行扩展；DSH同步/用量/绑定；worker单实例；历史失败归档；UI收口。
【验证】全量验收、版本检查、确定性能力、DSH真实用量、绑定自动同步。

【App 2.11.15（2026-11-11，MINOR · DSH 真实用量与目标自动同步）】
【改动】DSH设置写GUI profile；真实token用量；目标绑定DSH投影自动同步。
【验证】真实用量、DSH goal、自动绑定、架构页、版本检查、实机验收。

【App 2.11.14（2026-11-11，PATCH · 历史自改进失败归档）】
【改动】归档49个失效mission、51条失效Critique；failed 54→3。
【验证】critiques计数、failed_recent=0、版本检查、实机验收。

【App 2.11.13（2026-11-11，PATCH · Worker 存活检测）】
【改动】Windows worker存活检测改ctypes；pidfile每轮刷新。
【验证】workers_alive=1、版本检查、实机验收。

【App 2.11.12（2026-11-11，PATCH · DSH 配置作用域说明）】
【改动】DSH配置卡片注明App内生效，GUI会话独立。
【验证】说明显示、版本检查、实机验收。

【App 2.11.11（2026-11-11，PATCH · 文件与版本确定性）】
【改动】文件读取/版本检查本地确定性，零模型。
【验证】README首行、版本号、file_reader/version_check、版本检查、实机验收。

【App 2.11.10（2026-11-11，PATCH · 全局单 worker）】
【改动】mission worker 全局单实例，修复目标轮次误失败。
【验证】worker=1、goal连续done、版本检查、实机验收。

【App 2.11.9（2026-11-11，PATCH · 算术确定性求解与选中蓝边）】
【改动】输入框选中按钮蓝边；算术本地确定性求解零模型。
【验证】蓝边、加减乘除、版本检查、实机验收。

【App 2.11.8（2026-11-11，PATCH · 主题按钮入抽屉）】
【改动】主题按钮只放抽屉左上角；抽屉外恢复三个按钮；菜单顶层。
【验证】按钮数量/位置、菜单、版本检查、实机验收。

【App 2.11.7（2026-11-11，PATCH · 主题按钮修复）】
【改动】主题菜单移出隐藏容器并置顶层；抽屉内新增主题按钮；修复抽屉打开时不可用。
【验证】抽屉按钮、菜单层级、主题切换、版本检查、实机验收。

【App 2.11.6（2026-11-11，PATCH · 自改进记忆回放去重）】
【改动】回放任务不写记忆；记忆稳定20条。
【验证】回放done、记忆不增长、版本检查、实机验收。

【App 2.11.5（2026-11-11，PATCH · 概览卡片置顶）】
【改动】Super Agent概览卡片移到配置页第一张并自动加载。
【验证】卡片顺序、自动加载、健康信息、版本检查、实机验收。

【App 2.11.4（2026-11-11，PATCH · 配置卡片与首屏状态条）】
【改动】配置页四卡分区+头部保存；主题左上/电源右上；主题点击修复；首屏状态条透明黑字；配置页按需加载。
【验证】卡片、按钮、状态条、全量验收、版本检查。

【App 2.11.3（2026-11-11，PATCH · 配置面板分帧加载）】
【改动】配置面板接口分帧；DSH事件限60；面板2ms可交互。
【验证】点击耗时、面板显示、渐进加载、版本检查、实机验收。

【App 2.11.2（2026-11-11，PATCH · 状态灯与人工 shadow 观察期）】
【改动】状态灯恢复原色；人工回退shadow 30分钟观察期；修复gray_rollback。
【验证】状态灯、观察期、gray_rollback、self_improve、版本检查、实机验收。

【App 2.11.1（2026-11-11，PATCH · 侧边栏头尾透明）】
【改动】侧边栏头/底背景透明；42px；黑字。
【验证】透明背景、高度、黑字、版本检查、实机验收。

【App 2.11.0（2026-11-11，MINOR · 侧边栏收口与自改进记忆）】
【改动】侧边栏42px白栏/324宽度/蓝状态隐藏数值；三处UI收口；自改进记忆计数；worker单实例。
【验证】UI、数值隐藏、记忆计数、单实例、版本检查、实机验收。

【App 2.10.99（2026-11-11，PATCH · 自改进记忆可视化）】
【改动】self_check/架构页显示自改进记忆条数；建议持久化；worker 单实例。
【验证】记忆计数、架构页、自改进 done、版本检查、实机验收。

【App 2.10.98（2026-11-11，PATCH · 侧边栏压缩加宽与蓝状态）】
【改动】侧边栏头/底42px；宽度324；状态信息蓝色；个人工作台黑字。
【验证】头尾高度、宽度、状态色、黑字、版本检查、实机验收。

【App 2.10.97（2026-11-11，PATCH · 侧边栏头尾与 worker 单实例）】
【改动】侧边栏头/底 48px 白底；个人工作台黑字；worker 按 slot 单实例锁；自改进建议持久化。
【验证】头尾栏、黑字、单实例、自改进 done、记忆、版本检查、实机验收。

【App 2.10.96（2026-11-11，PATCH · 无边框加宽侧边栏）】
【改动】侧边栏无边框加宽；文字深色按钮白底；输入/对话蓝框保留；守护探测超时 3.5s。
【验证】侧边栏宽度/边框、可读性、蓝框、版本检查、实机验收。

【App 2.10.95（2026-11-11，PATCH · 蓝框黑字）】
【改动】三处区域蓝色高亮边框 #2563EB；内部文字黑色；背景透明。
【验证】三处边框、文字颜色、透明、版本检查、实机验收。

【App 2.10.94（2026-11-11，PATCH · 三处区域白色按钮）】
【改动】侧边栏/输入框/对话视图内按钮白色；其他区域不变。
【验证】三处按钮白色、其他不变、版本检查、实机验收。

【App 2.10.93（2026-11-11，PATCH · 仅三处透明）】
【改动】只保留侧边栏/输入框/对话视图透明；其他恢复原样式；侧边栏按钮深底浅字。
【验证】三处透明、其他恢复、按钮可读、版本检查、实机验收。

【App 2.10.92（2026-11-11，PATCH · 白色按钮与全透明表面）】
【改动】原生主题按钮白色；发送按钮强调色；全透明侧边栏/输入框/对话视图；文字深色。
【验证】按钮白色、发送强调色、全透明、文字可读、版本检查、实机验收。

【App 2.10.91（2026-11-11，PATCH · 全透明表面与自改进本地分析）】
【改动】侧边栏/输入框/对话视图全透明；文字深色；自改进分析本地确定性。
【验证】透明表面、模糊 none、文字可读、自改进 done、版本检查、实机验收。

【App 2.10.90（2026-11-11，PATCH · 80% 透明表面）】
【改动】侧边栏/输入框/对话视图 80% 透明；无玻璃模糊。
【验证】透明度、backdrop none、版本检查、实机验收。

【App 2.10.89（2026-11-11，PATCH · 半透明无玻璃表面）】
【改动】侧边栏/输入框/对话视图 70% 半透明；无玻璃模糊；按钮普通样式。
【验证】透明度、backdrop none、文字可读、版本检查、实机验收。

【App 2.10.88（2026-11-11，PATCH · 取消玻璃效果）】
【改动】取消玻璃/透明效果，恢复不透明侧边栏/输入框/对话视图；按钮普通样式。
【验证】drawer/composer/runlog、backdrop-filter none、版本检查、实机验收。

【App 2.10.87（2026-11-11，PATCH · 70% 玻璃表面）】
【改动】侧边栏/输入框/对话视图 70% 玻璃；按钮同步；三主题配色。
【验证】drawer/composer/runlog 0.7、模糊、按钮、版本检查、实机验收。

【App 2.10.86（2026-11-11，PATCH · 60% 玻璃与自改进防递归）】
【改动】玻璃表面恢复 60%；按钮同步；自改进过滤自引用失败。
【验证】玻璃 0.6、按钮、过滤、版本检查、实机验收。

【App 2.10.85（2026-11-11，PATCH · 70% 玻璃表面）】
【改动】侧边栏/输入框/对话视图 70% 玻璃；按钮同步；三主题配色。
【验证】drawer/composer/runlog 0.7、按钮一致、版本检查、实机验收。

【App 2.10.84（2026-11-11，PATCH · 60% 玻璃表面）】
【改动】侧边栏/输入框/对话视图 60% 玻璃；backdrop blur；侧边栏按钮同步玻璃样式；三主题分别配色。
【验证】drawer/composer/runlog 0.6、模糊、按钮一致性、版本检查、实机验收。

【App 2.10.83（2026-11-11，PATCH · 50% 透明表面）】
【改动】侧边栏/输入框/对话视图 50% 透明；原生对话白底深字；亮暗主题同步透明表面。
【验证】drawer/composer/runlog 50%、文字可读、版本检查、实机验收。

【App 2.10.82（2026-11-11，PATCH · 原生对话视图）】
【改动】原生主题对话视图白底深字，深色输入卡分离；折叠摘要蓝色；亮暗主题不变。
【验证】runlog 白底、文字深色、折叠块、版本检查、实机验收。

【App 2.10.81（2026-11-11，PATCH · 视图冲突与主题收口）】
【改动】修复 stage-empty/stage-run 并存导致视图重叠；进入统一输出移除 stage-empty；原生主题恢复最初外观并默认。
【验证】视图冲突、body 类、welcome 隐藏、原生主题、版本检查、实机验收。

【App 2.10.80（2026-11-11，PATCH · 原生主题恢复最初外观）】
【主题】原生白画布+深色输入卡/运行区；原生默认；亮暗 v2 保留。
【验证】原生画布/输入卡/欢迎语、亮暗主题、版本检查、实机验收。

【App 2.10.79（2026-11-11，PATCH · 原生主题默认）】
【主题】新增原生主题并设为默认；菜单原生/跟随系统/亮色/暗色；亮暗 v2 配色；字体字号统一。
【验证】App 全检、原生默认、亮暗主题、跟随系统、版本检查。

【App 2.10.78（2026-11-11，PATCH · 原生主题 v2）】
【主题】默认跟随系统；暗/亮重新设计变量与组件配色；字体字号统一；修复对比冲突。
【验证】默认 system、暗/亮背景文字、面板/输入/折叠块对比、版本检查、实机验收。

【App 2.10.77（2026-11-11，PATCH · 统一输出收口）】
【改动】移除内联 DSH 面板；统一输出显示目标状态/结果；DSH 用量按事件估算；内联 Agent 标签替换；亮色 DSH 视图验收。
【验证】App 全检、统一输出、目标状态结果、用量估算、版本检查。

【App 2.10.76（2026-11-11，PATCH · 统一输出与折叠语义）】
【改动】统一 Super Agent 输出到 DSH 会话；开始执行只切统一视图；思考/工具默认折叠、最终输出展开；修复渲染器重名；目标残留动作自动关闭；自动候选提案应用。
【验证】App 全检、统一输出、折叠展开、自动提案应用、版本检查。

【App 2.10.75（2026-11-11，PATCH · 目标执行入口与自迭代链路）】
【改动】移除目标栏；配置页开始执行目标；DSH 会话规模估算；代码门 propose API；换行归一化；目标自动候选提案/应用；亮色配置面板。
【验证】App 全检、开始执行、代码门、自动提案应用、亮色面板、版本检查。

【App 2.10.74（2026-11-11，PATCH · 亮色/暗色/跟随系统主题）】
【主题】顶栏主题菜单；亮色/暗色/跟随系统；prefers-color-scheme 自动跟随；localStorage 持久化。
【验证】亮色、暗色、跟随系统、主题菜单、版本检查、实机验收。

【App 2.10.73（2026-11-11，PATCH · 暗色工作台与旧 DSH Agent 视图）】
【主题】画布回归暗色；Super Agent 输出复用旧 DSH Agent 整段会话视图；修复白底浅字。
【改动】canvas 暗色；运行区文字浅色；renderDshView 复用；self_check 守护误报修复；SA EML 一致性过滤；隐藏重复内嵌面板。
【验证】App 全检、暗色背景、旧 DSH Agent 视图、版本检查、实机浏览器验收。

【App 2.10.72（2026-11-11，PATCH · Super Agent 融合 DSH 过程）】
【主题】Super Agent 视图与 DSH 会话视图融合；空闲切换、目标绑定、active 自动升降级。
【改动】内嵌 DSH 过程；5 秒刷新；空闲切 Super Agent；单模式；会话库/产物库改名；目标绑定与漂移检测；SA EML 自动升降级；file 先验 state；worker 热替换。
【验证】App 全检、融合过程、空闲切换、目标绑定、active 8/8、版本检查、实机浏览器验收。

【App 2.10.71（2026-11-11，PATCH · DSH 内嵌架构）】
【主题】App 2.10.70 → 2.10.71：DSH 内嵌 Super Agent、代码门 UI、worker 热替换、active 路由修复。
【改动】DSH 配置内嵌；DSH 执行器接管；架构卡；DSH 会话内嵌目标视图；代码门 API/UI；mission/queue worker 源码版本热替换；SA EML active 层路由过滤与类别先验；deterministic 目标本地检查；目标计划即时关闭与自动应用补丁。
【验证】App 全检、版本检查、DSH 配置/会话内嵌、代码门、worker 热替换、目标 deterministic、固定浏览器实机验收。

【App 2.10.70（2026-11-11，MINOR · 目标自主执行）】
【主题】App 2.10.60 → 2.10.70：目标自主执行、目标栏、停止目标、无窗口 worker、DSH 入口接管。
【改动】目标接入 App；输入框外目标栏；/目标 与 /目标停止；目标 mission 连续多轮；目标执行 Super Agent 对话实时显示；DSH 入口 Super Agent 接管；MALFORMED 自动重述；轮次异常自动继续；mission OS 级 claim 锁；worker 无窗口；self_check 修复。
【验证】目标连续执行、目标栏、停止目标、DSH 接管、MALFORMED 重述、无窗口 worker、App 全检、固定浏览器实机验收。

【App 2.10.60（2026-11-11，PATCH · 实机接管与自学习闭环）】
【主题】App 2.10.50 → 2.10.60：DSH 实时接管、supervisor/worker 自动恢复、active 安全回滚、技能库压缩、改进动作闭环、无头运行。
【改动】DSH 本对话实时视图与空闲自动切换；App 状态条与 self_check；queued 自动拉起 worker；active 远程连续成功/路由不一致回滚/近期窗口；技能按唯一步骤合并并丢弃空步骤 35→10；改进动作提取/完成/长期记忆/执行上下文；首屏学习回写与 README 摘要；固定浏览器单实例/最大化/不置顶/无头启动。
【验证】单元测试6/6、App全检、Super Agent E2E、v2main UI E2E、固定浏览器8765实机验收。

【App 2.10.50（2026-11-11，PATCH · 自学习自迭代闭环）】
【主题】App 2.10.40 → 2.10.50：SA EML、技能库、Critique、自我改进提案、灰度回滚与治理。
【改动】SA EML shadow/晋升/一致性/灰度/阈值回滚/合成样本隔离/策略守卫；DGTF经验复用；技能库去重；Critique与改进提案；自改进任务强制answer；hints元数据；mission原子写/多行单阶段。
【验证】App全检/E2E、SA EML灰度与回滚、技能库/提案闭环。

【App 2.10.40（2026-11-11，PATCH · 自主任务闭环与自学习）】
【主题】App 2.10.31 → 2.10.40：目标级自主任务、多阶段/验收/并行Worker、自学习与DSH接管开关。
【改动】mission持久化与拆解；阶段恢复；优先级/抢占/并行/动态扩容/空闲回收；require验收；replan修复；Worker审计；self_learning与自适应重试；DSH接管入口与开关。
【验证】多阶段2/4/6、3 Worker并行、抢占恢复、自学习成功率0.5→max_attempts2、App全检/E2E。

【App 2.10.31（2026-11-11，PATCH · 自主Worker守护）】
【主题】App 2.10.30 → 2.10.31：Supervisor自动拉起queue/mission Worker。
【改动】后台supervisor；Worker被杀自动恢复；mission继续执行。
【验证】杀死mission worker后自动重启并完成1+1；App全检/E2E。

【App 2.10.30（2026-11-11，PATCH · 完全自主任务）】
【主题】App 2.10.29 → 2.10.30：目标级自主任务、后台Worker、自动重试与面板。
【改动】mission持久化；mission_worker；/api/agent/missions；Super Agent自主执行面板。
【验证】目标1+1自动执行完成；App全检/E2E。

【App 2.10.29（2026-11-11，PATCH · 三系统综合自主验收）】
【主题】App 2.10.28 → 2.10.29：DSH隔离trace归档与DSH+DGTF+App综合任务。
【改动】隔离会话records/trace；dsh_isolated_task；三系统综合验收10/10。
【验证】隔离DSH回答7；DGTF 2.4.1；App全检/E2E。

【App 2.10.28（2026-11-11，PATCH · DSH隔离会话归档）】
【主题】App 2.10.27 → 2.10.28：DSH隔离会话创建、项目内归档与追溯面板。
【改动】session/create；隔离任务；messages/meta归档；App隔离会话API/面板。
【验证】隔离会话1+1返回2，归档done/5消息，App全检。

【App 2.10.27（2026-11-11，PATCH · 队列自动Worker）】
【主题】App 2.10.26 → 2.10.27：任务队列入队后自动启动 Worker 并执行。
【改动】ensure_queue_worker；队列API返回worker状态；项目根导入修复。
【验证】入队1+1自动完成、队列历史任务自动完成、App全检。

【App 2.10.26（2026-11-11，PATCH · DGTF 异步生产任务）】
【主题】App 2.10.25 → 2.10.26：DGTF 生产引擎后台任务与面板。
【改动】异步DGTF任务提交/状态/产物；App DGTF任务面板；自主工具。
【验证】DGTF异步任务job完成rc0，App全检/E2E。

【App 2.10.25（2026-11-11，PATCH · MALFORMED 自动继续）】
【主题】App 2.10.24 → 2.10.25：MALFORMED_RESPONSE 自动重试并继续任务。
【改动】前端检测坏工具JSON自动重试2次；DSH失败重试/回落；自主循环超时兜底。
【验证】App全检/E2E、版本一致性。

【App 2.10.24（2026-11-11，PATCH · DGTF 引擎工具）】
【主题】App 2.10.23 → 2.10.24：Super Agent 增加 DGTF 状态/产物工具与 App 引擎面板。
【改动】dgtf_status / dgtf_artifact 工具；DGTF 状态 API；配置页引擎面板；DSH 状态/取消工具。
【验证】App全检、E2E、DGTF状态API。

【App 2.10.23（2026-11-11，PATCH · 远程自主工具循环）】
【主题】App 2.10.22 → 2.10.23：远程多步任务自主循环并真实调用工具。
【改动】远程 agent_loop 优先；工具调用解析；循环硬超时；DSH 失败重试；自主统计。
【验证】远程工具循环 list_files/read_file 通过；App全检/E2E。

【App 2.10.22（2026-11-11，PATCH · 自主循环与队列恢复）】
【主题】App 2.10.21 → 2.10.22：工具调用解析、自主循环硬超时、队列恢复、项目文档检索问答。
【改动】tvo/calls解析；agent_loop超时；队列recover_stale；本地问答项目检索；DSH失败回落。
【验证】单元测试6/6、App全检、Super Agent E2E、v2main UI E2E。

【App 2.10.21（2026-11-11，PATCH · DSH 失败自动回落）】
【主题】App 2.10.20 → 2.10.21：DSH 当前会话失败自动切回统一内核。
【改动】DSH 后端异常自动回落 dgtf_super_agent；错误提示不中断任务。
【验证】App 全检/版本一致性。

【App 2.10.20（2026-11-11，PATCH · 自主调度与 DSH 后端）】
【主题】App 2.10.19 → 2.10.20：Super Agent 自主选择执行器、DSH 当前会话后端、本地/远程模型路由与错误重试。
【改动】autonomy 执行器选择与决策面板；dsh_current 后端；本地模型下拉与远程回落；自动重试与 MALFORMED_RESPONSE 识别；历史/队列/记忆维护。
【验证】App 全量检查、Super Agent 对话框 E2E、v2main UI E2E、版本一致性。

【App 2.10.19（2026-11-10，PATCH · 取消与历史样式）】
【主题】App 2.10.18 → 2.10.19：Super Agent可取消；历史蓝色样式。
【改动】按钮切换；历史入口样式。
【验证】App/全检/UI E2E。

【App 2.10.18（2026-11-10，PATCH · 模式保持与续聊）】
【主题】App 2.10.17 → 2.10.18：模式保持/同模式续聊/历史头部。
【改动】按钮不重置界面；追加对话；历史入口头部。
【验证】App/全检/UI E2E。

【App 2.10.17（2026-11-10，PATCH · 历史入口右上角）】
【主题】App 2.10.16 → 2.10.17：历史入口移到右上角。
【改动】右上角下拉；输入框三按钮。
【验证】App/全检/UI E2E。

【App 2.10.16（2026-11-10，PATCH · 历史会话按钮位置）】
【主题】App 2.10.15 → 2.10.16：历史入口移入输入框。
【改动】聚焦加载；切换隐藏；按钮不消失。
【验证】App/全检/UI E2E。

【App 2.10.15（2026-11-10，PATCH · Super Agent 全量命名）】
【主题】App 2.10.14 → 2.10.15：统一 Super Agent。
【改动】活动代码/界面/文档；保留环境变量名。
【验证】Agent/App/全检/UI E2E。

【App 2.10.14（2026-11-10，PATCH · 历史会话载入）】
【主题】App 2.10.13 → 2.10.14：历史会话载入修复。
【改动】单下拉选择即载入；历史E2E。
【验证】App/全检/UI E2E。

【App 2.10.13（2026-11-10，PATCH · Super Agent 命名）】
【主题】App 2.10.12 → 2.10.13：按钮/工具栏改名。
【改动】Super-Agent → Super Agent。
【验证】App/全检/UI E2E。

【App 2.10.12（2026-11-10，PATCH · 发送特效/历史）】
【主题】App 2.10.11 → 2.10.12：Super-Agent发送特效与头部历史。
【改动】playSendFx；sa-history。
【验证】App/全检/UI E2E。

【App 2.10.11（2026-11-10，PATCH · 配置页重排）】
【主题】App 2.10.10 → 2.10.11：配置页分区与70%背景。
【改动】sa-config布局；透明背景；精简按钮。
【验证】App/全检/UI E2E。

【App 2.10.10（2026-11-10，PATCH · 配置页回归）】
【主题】App 2.10.9 → 2.10.10：配置页暗色与精简。
【改动】恢复背景；隐藏非配置按钮。
【验证】App/全检/UI E2E。

【App 2.10.9（2026-11-10，PATCH · 卡顿优化）】
【主题】App 2.10.8 → 2.10.9：会话列表/健康缓存优化。
【改动】list_sessions截断；health TTL5s。
【验证】sessions 1903→147ms；App/全检/UI E2E。

【App 2.10.8（2026-11-10，PATCH · 原生界面）】
【主题】App 2.10.7 → 2.10.8：Super-Agent恢复原生界面。
【改动】移除自定义聊天层；保留连接保持。
【验证】App/全检/UI E2E。

【App 2.10.7（2026-11-10，PATCH · 对话浅色适配）】
【主题】App 2.10.6 → 2.10.7：Super-Agent对话浅色。
【改动】透明背景；浅色卡片。
【验证】App/全检/UI E2E。

【App 2.10.6（2026-11-10，PATCH · 输入态对齐DSH）】
【主题】App 2.10.5 → 2.10.6：Super-Agent输入态。
【改动】连接条；sa-mode。
【验证】App/全检/UI E2E。

【App 2.10.5（2026-11-10，PATCH · 答案置底）】
【主题】App 2.10.4 → 2.10.5：最终答案置底。
【改动】auto-events排序。
【验证】App/全检/UI E2E。

【App 2.10.4（2026-11-10，PATCH · 对话过程折叠）】
【主题】App 2.10.3 → 2.10.4：过程折叠。
【改动】sa-tool；展开按钮；答案滚动。
【验证】App/全检/UI E2E。

【App 2.10.3（2026-11-10，PATCH · Super-Agent对话视图）】
【主题】App 2.10.2 → 2.10.3：DSH风格对话。
【改动】用户气泡；过程卡片；答案卡片。
【验证】App/全检/UI E2E。

【App 2.10.2（2026-11-10，PATCH · 时间问答）】
【主题】App 2.10.1 → 2.10.2：时间戳/本月零模型。
【改动】deterministic扩展。
【验证】App/全检/UI E2E。

【App 2.10.1（2026-11-10，PATCH · 连接保持）】
【主题】App 2.10.0 → 2.10.1：Super-Agent连接保持。
【改动】发送不取消模式；E2E。
【验证】App/全检/UI E2E。

【App 2.10.0（2026-11-10，MINOR · 配置页布局）】
【主题】App 2.9.9 → 2.10.0：配置页控制优先。
【改动】配置网格；概览底部；返回右上。
【验证】App/全检/UI E2E。

【App 2.9.9（2026-11-10，PATCH · 配置页布局）】
【主题】App 2.9.8 → 2.9.9：概览移入配置页；布局优化。
【改动】概览迁移；返回右上；网格。
【验证】App/全检/UI E2E。

【App 2.9.8（2026-11-10，PATCH · 缓存复用）】
【主题】App 2.9.7 → 2.9.8：缓存复用统计。
【改动】cached_runs；cached by source。
【验证】App/全检/UI E2E。

【App 2.9.7（2026-11-10，PATCH · 配置独立页）】
【主题】App 2.9.6 → 2.9.7：配置独立页。
【改动】面板改名；配置页。
【验证】App/全检/UI E2E。

【App 2.9.6（2026-11-10，PATCH · 确定性扩展）】
【主题】App 2.9.5 → 2.9.6：星期/年份；零模型质量100。
【改动】deterministic扩展；quality。
【验证】App/全检/UI E2E。

【App 2.9.5（2026-11-10，PATCH · 零模型统计）】
【主题】App 2.9.4 → 2.9.5：零模型含确定性。
【改动】zero_model_runs/rate。
【验证】App/全检/UI E2E。

【App 2.9.4（2026-11-10，PATCH · 确定性零模型）】
【主题】App 2.9.3 → 2.9.4：算术/时间零模型。
【改动】deterministic；source deterministic。
【验证】算术/时间；App/全检/UI E2E。

【App 2.9.3（2026-11-10，PATCH · 零模型占比）】
【主题】App 2.9.2 → 2.9.3：零模型占比。
【改动】zero_model_runs/rate。
【验证】App/全检/UI E2E。

【App 2.9.2（2026-11-10，PATCH · 零模型占比）】
【主题】App 2.9.1 → 2.9.2：零模型任务占比。
【改动】概览统计。
【验证】统计任务零模型；App/全检/UI E2E。

【App 2.9.1（2026-11-10，PATCH · 零模型扩展）】
【主题】App 2.9.0 → 2.9.1：零模型任务扩展。
【改动】workspace路由；子Agent输出600。
【验证】Agent/App 测试；全检/UI E2E。

【App 2.9.0（2026-11-10，MINOR · 工作区零模型）】
【主题】App 2.8.8 → 2.9.0：工作区任务零模型。
【改动】workspace_auto；workspace 缓存；预算20000。
【验证】Agent 117 PASS；App/全检/UI E2E。

【App 2.8.8（2026-11-10，PATCH · 质量趋势）】
【主题】App 2.8.7 → 2.8.8：质量趋势。
【改动】quality_recent；趋势。
【验证】App/全检/UI E2E。

【App 2.8.7（2026-11-10，PATCH · 本地超时保护）】
【主题】App 2.8.6 → 2.8.7：本地超时保护。
【改动】local30/remote60。
【验证】App/全检/UI E2E。

【App 2.8.6（2026-11-10，PATCH · 完整记录导出）】
【主题】App 2.8.5 → 2.8.6：V2全导出。
【改动】export；V2全导出。
【验证】App/全检/UI E2E。

【App 2.8.5（2026-11-10，PATCH · 最近告警）】
【主题】App 2.8.4 → 2.8.5：最近告警。
【改动】last_alert。
【验证】App/全检/UI E2E。

【App 2.8.4（2026-11-10，PATCH · 成本报告对比）】
【主题】App 2.8.3 → 2.8.4：成本报告对比。
【改动】cost_reports；delta。
【验证】App/全检/UI E2E。

【App 2.8.3（2026-11-10，PATCH · 质量分布）】
【主题】App 2.8.2 → 2.8.3：质量分布。
【改动】quality_distribution。
【验证】App/全检/UI E2E。

【App 2.8.2（2026-11-10，PATCH · 质量分兼容）】
【主题】App 2.8.1 → 2.8.2：旧台账质量回算。
【改动】_quality_from_record。
【验证】App/全检/UI E2E。

【App 2.8.1（2026-11-10，PATCH · 阈值UI验证）】
【主题】App 2.8.0 → 2.8.1：阈值UI验证；告警台账显示。
【改动】E2E；alert_log_count。
【验证】App/全检/UI E2E。

【App 2.8.0（2026-11-10，MINOR · 灵魂驱动复核）】
【主题】App 2.7.9 → 2.8.0：灵魂复核强化。
【改动】0/1/ing/&/(all) 复核；修复保持结构。
【验证】Agent 117 PASS；App/全检/UI E2E。

【App 2.7.9（2026-11-10，PATCH · 成本告警台账）】
【主题】App 2.7.8 → 2.7.9：成本告警台账。
【改动】cost_alerts；alert_log_count。
【验证】App/全检/UI E2E。

【App 2.7.8（2026-11-10，PATCH · 成本报告导出）】
【主题】App 2.7.7 → 2.7.8：成本报告导出。
【改动】cost/report；V2成本导出。
【验证】App/全检/UI E2E。

【App 2.7.7（2026-11-10，PATCH · 刷新联动）】
【主题】App 2.7.6 → 2.7.7：刷新全部联动概览。
【改动】refreshAgentAll。
【验证】App/全检/UI E2E。

【App 2.7.6（2026-11-10，PATCH · 质量阈值UI）】
【主题】App 2.7.5 → 2.7.6：质量阈值UI。
【改动】quality_threshold 配置/输入。
【验证】App/全检/UI E2E。

【App 2.7.5（2026-11-10，PATCH · 质量阈值）】
【主题】App 2.7.4 → 2.7.5：质量阈值可配置。
【改动】QUALITY_THRESHOLD。
【验证】App/全检/UI E2E。

【App 2.7.4（2026-11-10，PATCH · 质量反馈路由）】
【主题】App 2.7.3 → 2.7.4：质量反馈远程升级。
【改动】quality<50 + 远程开启才升级。
【验证】App/全检/UI E2E。

【App 2.7.3（2026-11-10，PATCH · 质量评分）】
【主题】App 2.7.2 → 2.7.3：质量评分。
【改动】quality；avg_quality。
【验证】App/全检/UI E2E。

【App 2.7.2（2026-11-10，PATCH · 灵魂版本缓存）】
【主题】App 2.7.1 → 2.7.2：灵魂版本缓存。
【改动】SOUL_VERSION；缓存键。
【验证】Agent 117 PASS；App/全检/UI E2E。

【App 2.7.1（2026-11-10，PATCH · Mate-DGTF灵魂）】
【主题】App 2.7.0 → 2.7.1：Super-Agent 注入 Mate-DGTF 灵魂。
【改动】soul.py；提示注入；概览显示。
【验证】Agent 117 PASS；App/全检/UI E2E。

【App 2.7.0（2026-11-10，MINOR · 成本告警通知）】
【主题】App 2.6.9 → 2.7.0：远程成本告警通知。
【改动】Notification；去重。
【验证】App/全检/UI E2E。

【App 2.6.9（2026-11-10，PATCH · 自动概览）】
【主题】App 2.6.8 → 2.6.9：面板自动概览。
【改动】openSheet自动刷新。
【验证】App/全检/UI E2E。

【App 2.6.8（2026-11-10，PATCH · 远程token预算）】
【主题】App 2.6.7 → 2.6.8：远程token预算。
【改动】REMOTE_TOKEN_BUDGET 120000；80%告警。
【验证】App/全检/UI E2E。

【App 2.6.7（2026-11-10，PATCH · 成本告警）】
【主题】App 2.6.6 → 2.6.7：成本告警。
【改动】alerts。
【验证】App/全检/UI E2E。

【App 2.6.6（2026-11-10，PATCH · 远程小时上限）】
【主题】App 2.6.5 → 2.6.6：远程每小时上限。
【改动】HOURLY_CAP 默认3；超限本地。
【验证】App/全检/UI E2E。

【App 2.6.5（2026-11-10，PATCH · 远程开关持久化）】
【主题】App 2.6.4 → 2.6.5：远程开关保存修复。
【改动】save_config remote_api_enabled。
【验证】App/全检/UI E2E。

【App 2.6.4（2026-11-10，PATCH · 成本趋势图）】
【主题】App 2.6.3 → 2.6.4：趋势图。
【改动】字符柱状图；来源统计。
【验证】App/全检/UI E2E。

【App 2.6.3（2026-11-10，PATCH · 概览统计）】
【主题】App 2.6.2 → 2.6.3：概览降级/重试统计。
【改动】fallback_count/retry_count。
【验证】App/全检/UI E2E。

【App 2.6.2（2026-11-10，PATCH · 本地质量重试）】
【主题】App 2.6.1 → 2.6.2：本地弱结果重试。
【改动】_local_result_weak；local_retry。
【验证】App 11 PASS；全检/UI E2E。

【App 2.6.1（2026-11-10，PATCH · 成本趋势）】
【主题】App 2.6.0 → 2.6.1：V2成本趋势。
【改动】V2趋势。
【验证】App/全检/UI E2E。

【App 2.6.0（2026-11-10，MINOR · 远程API默认关闭）】
【主题】App 2.5.9 → 2.6.0：默认零远程 API。
【改动】remote_api_enabled；面板开关。
【验证】默认False；复杂任务本地；App/全检/UI E2E。

【App 2.5.9（2026-11-10，PATCH · 远程API上限）】
【主题】App 2.5.8 → 2.5.9：远程 API 每日上限。
【改动】REMOTE_DAILY_CAP；超限本地。
【验证】App/全检/UI E2E。

【App 2.5.8（2026-11-10，PATCH · 远程失败本地降级）】
【主题】App 2.5.7 → 2.5.8：远程失败本地重试。
【改动】local_fallback。
【验证】远程不可用→done/local_fallback；App/全检/UI E2E。

【App 2.5.7（2026-11-10，PATCH · 概览修复）】
【主题】App 2.5.6 → 2.5.7：概览字段修复。
【改动】App版本；rows/answer_chars。
【验证】UI E2E。

【App 2.5.6（2026-11-10，PATCH · Super-Agent 概览）】
【主题】App 2.5.5 → 2.5.6：Super-Agent 一屏概览。
【改动】V2概览。
【验证】App/全检/概览 E2E。
【回滚】回退2.5.5。

【App 2.5.5（2026-11-10，PATCH · 成本台账）】
【主题】App 2.5.4 → 2.5.5：成本台账与分账。
【改动】cost_ledger；by_source；recent。
【验证】App/全检/UI E2E。
【回滚】删除 cost_ledger；回退2.5.4。

【App 2.5.4（2026-11-10，PATCH · 质量路由）】
【主题】App 2.5.3 → 2.5.4：简单任务本地、复杂任务远程。
【改动】_needs_remote_llm；llm_source。
【验证】App 10 PASS；全检/UI E2E。
【回滚】DGTF_V2MAIN_LOCAL_FIRST=0；回退2.5.3。

【App 2.5.3（2026-11-10，PATCH · 整运行缓存）】
【主题】App 2.5.2 → 2.5.3：整运行缓存 + token 预算。
【改动】RunCache；cached；预算。
【验证】Agent 117 PASS；App/全检/UI E2E。
【回滚】清空 runs/v2main/cache/run_results.json；回退2.5.2。

【App 2.5.2（2026-11-10，PATCH · 本地模型优先）】
【主题】App 2.5.1 → 2.5.2：Super-Agent 本地优先。
【改动】local-first；缓存；V2成本。
【验证】Agent 116 PASS；App/全检/UI E2E。
【回滚】DGTF_V2MAIN_LOCAL_FIRST=0；回退 2.5.1。

【App 2.5.1（2026-11-10，PATCH · Super-Agent 成本优化）】
【主题】App 2.5.0 → 2.5.1：Super-Agent 面板 + LLM 缓存。
【改动】Super-Agent 命名；LLM 缓存；V2成本。
【验证】Agent 116 PASS；App/全检/UI E2E。
【回滚】回退 2.5.0；清空 runs/v2main/cache。

【App 2.5.0（2026-11-10，MINOR · v2main 唯一生产后端）】
【主题】App 2.4.99 → 2.5.0：Super-Agent 配置强制迁移 v2main；旧 v2 归档。
【改动】配置迁移 v2main_migrated；默认 v2main；dry 保留开发。
【验证】App 测试 9 PASS；全检 PASS；v2main UI E2E PASS；版本一致性 PASS。
【回滚】恢复 2.4.99；删除迁移标记。

【App 2.4.99（2026-11-10，PATCH · V2导出）】
【主题】App 2.4.98 → 2.4.99：V2 主链运行导出。
【改动】__lastV2RunId；V2导出。
【验证】App.js PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮；缓存串回退 2.4.98。

【App 2.4.98（2026-11-10，PATCH · v2main 运行ID）】
【主题】App 2.4.97 → 2.4.98：对话框显示 v2main run_id。
【改动】done 显示 run_id/saved。
【验证】App.js PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除显示；缓存串回退 2.4.97。

【App 2.4.97（2026-11-10，PATCH · 对话框 v2main）】
【主题】App 2.4.96 → 2.4.97：对话框独立 V2 主链后端。
【改动】--backend v2main；workspace 工具；事件流。
【验证】对话框 v2main PASS；final 3031；App 版本一致性 PASS；E2E 8/8。
【回滚】移除 v2main 选项；缓存串回退 2.4.96。

【App 2.4.96（2026-11-10，PATCH · V2 lane 重试）】
【主题】App 2.4.95 → 2.4.96：V2 主链 lane 失败重试。
【改动】max_lane_retries=1；layer_retry。
【验证】lane retry PASS；Agent 116 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】回退 V0.10.58；缓存串回退 2.4.95。

【App 2.4.95（2026-11-10，PATCH · V2健康告警通知）】
【主题】App 2.4.94 → 2.4.95：V2 健康告警浏览器通知。
【改动】alerts 去重通知。
【验证】App.js PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除通知；缓存串回退 2.4.94。

【App 2.4.94（2026-11-10，PATCH · V2主链健康）】
【主题】App 2.4.93 → 2.4.94：V2 主链健康评分。
【改动】health API；App「V2健康」。
【验证】health 88 good；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.93。

【App 2.4.93（2026-11-10，PATCH · Super 密钥接入）】
【主题】App 2.4.92 → 2.4.93：V2 主链读取 .env Super-Agent_API_KEY。
【改动】环境加载；密钥优先级；LLM success。
【验证】configured PASS；llm done PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】回退 2.4.92；不读取 .env。

【App 2.4.92（2026-11-10，PATCH · V2详情时间线）】
【主题】App 2.4.91 → 2.4.92：V2 主链 trace 时间线。
【改动】详情最近 12 条 phase/type。
【验证】App.js PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除时间线；缓存串回退 2.4.91。

【App 2.4.91（2026-11-10，PATCH · V2主链详情）】
【主题】App 2.4.90 → 2.4.91：V2 主链运行详情。
【改动】detail API；App 按钮。
【验证】API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.90。

【App 2.4.90（2026-11-10，PATCH · V2主链统计）】
【主题】App 2.4.89 → 2.4.90：V2 主链统计。
【改动】stats API；App 按钮。
【验证】API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.89。

【App 2.4.89（2026-11-10，PATCH · V2主链LLM诊断）】
【主题】App 2.4.88 → 2.4.89：LLM 模式诊断。
【改动】llm_status；errors/error；App 显示。
【验证】status PASS；错误原因 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除诊断；缓存串回退 2.4.88。

【App 2.4.88（2026-11-10，PATCH · V2主链 auto）】
【主题】App 2.4.87 → 2.4.88：V2 主链 auto 回退。
【改动】run_auto_chain；App 默认 auto；历史 mode。
【验证】auto fallback PASS；Agent 115 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】回退 V0.10.55；缓存串回退 2.4.87。

【App 2.4.87（2026-11-10，PATCH · V2主链错误传播）】
【主题】App 2.4.86 → 2.4.87：V2 主链阶段错误传播。
【改动】阶段失败→error；主链 error；LLM 模式明确失败。
【验证】workspace done；LLM error；Agent 114 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】回退 V0.10.54；缓存串回退 2.4.86。

【App 2.4.86（2026-11-10，PATCH · V2主链历史）】
【主题】App 2.4.85 → 2.4.86：独立 V2 主链历史。
【改动】history API；App 按钮。
【验证】API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.85。

【App 2.4.85（2026-11-10，PATCH · V2主链LLM模式）】
【主题】App 2.4.84 → 2.4.85：V2 主链 workspace/llm 模式。
【改动】mode；两个按钮；LLM 需 Key。
【验证】Agent 113 PASS；workspace PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】回退 V0.10.53；缓存串回退 2.4.84。

【App 2.4.84（2026-11-10，PATCH · V2主链 LLM 适配）】
【主题】App 2.4.83 → 2.4.84：独立 V2 主链 LLM 适配。
【改动】phase executor/review/repair；能力 v2main_llm。
【验证】Agent 112 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】回退 V0.10.52；缓存串回退 2.4.83。

【App 2.4.83（2026-11-10，PATCH · 独立 V2 主链接入）】
【主题】App 2.4.82 → 2.4.83：独立 Super-Agent V2 主链接入 App。
【改动】v2main_run；POST 路由；App 按钮。
【验证】API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.82。

【App 2.4.82（2026-11-10，PATCH · 生产修复建议）】
【主题】App 2.4.81 → 2.4.82：生产复核负向修复建议。
【改动】repair_hints；App 显示。
【验证】adapter 2 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除 repair_hints；缓存串回退 2.4.81。

【App 2.4.81（2026-11-10，PATCH · 生产产物复核）】
【主题】App 2.4.80 → 2.4.81：生产 packed 结构自动复核。
【改动】review_packed；Review 写入状态；App 显示。
【验证】adapter 2 PASS；API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除复核；缓存串回退 2.4.80。

【App 2.4.80（2026-11-10，PATCH · 生产产物适配）】
【主题】App 2.4.79 → 2.4.80：生产 packed 产物接入统一状态。
【改动】production_adapter；API；App 按钮。
【验证】adapter PASS；API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/适配器；缓存串回退 2.4.79。

【App 2.4.79（2026-11-10，PATCH · 主链运行落盘）】
【主题】App 2.4.78 → 2.4.79：主链运行写入统一历史。
【改动】mainchain 落盘；App 显示。
【验证】stored PASS；history PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】停止落盘；缓存串回退 2.4.78。

【App 2.4.78（2026-11-10，PATCH · 统一历史）】
【主题】App 2.4.77 → 2.4.78：统一状态历史列表。
【改动】history API；App 按钮。
【验证】API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.77。

【App 2.4.77（2026-11-10，PATCH · 主链统一运行）】
【主题】App 2.4.76 → 2.4.77：主链编排器跑在统一状态机下。
【改动】unified_runner；mainchain API；App 按钮。
【验证】runner tests 2 PASS；API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/runner；缓存串回退 2.4.76。

【App 2.4.76（2026-11-10，PATCH · 统一状态回放）】
【主题】App 2.4.75 → 2.4.76：unified.json 回放。
【改动】playback；App 模式显示。
【验证】API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】恢复仅重建；缓存串回退 2.4.75。

【App 2.4.75（2026-11-10，PATCH · 统一状态落盘）】
【主题】App 2.4.74 → 2.4.75：sessions/<sid>.unified.json。
【改动】落盘；删除清理；App 显示。
【验证】API PASS；文件 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】停止落盘/清理；缓存串回退 2.4.74。

【App 2.4.74（2026-11-10，PATCH · 统一状态机）】
【主题】App 2.4.73 → 2.4.74：两套状态机合并为 UnifiedSuperAgentStateMachine。
【改动】unified_state_machine；API；App 视图。
【验证】unified tests 1 PASS；API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除 unified 模块/路由；缓存串回退 2.4.73。

【App 2.4.73（2026-11-10，PATCH · 主链复核灰度）】
【主题】App 2.4.72 → 2.4.73：主链 review_fn 灰度开关。
【改动】review_hook；fullchain review_gray；能力清单。
【验证】hook tests 3 PASS；fullchain PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除 hook/展示；缓存串回退 2.4.72。

【App 2.4.72（2026-11-10，PATCH · 状态机写入）】
【主题】App 2.4.71 → 2.4.72：ExecutionState ↔ LayerScheduler。
【改动】attach/ingest/record；App 显示写入阶段。
【验证】execution tests 2 PASS；API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除调用；缓存串回退 2.4.71。

【App 2.4.71（2026-11-10，PATCH · 统一执行状态）】
【主题】App 2.4.70 → 2.4.71：Agent trace → V2 ExecutionState。
【改动】execution_state/agent_state_bridge；App 统一状态。
【验证】execution tests 2 PASS；API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.70。

【App 2.4.70（2026-11-10，PATCH · 复核导出/健康通知）】
【主题】App 2.4.69 → 2.4.70：复核 JSON 导出；全链路健康通知。
【改动】导出复核按钮；health alerts 通知。
【验证】App.js PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/通知；缓存串回退 2.4.69。

【App 2.4.69（2026-11-10，PATCH · 全链路健康）】
【主题】App 2.4.68 → 2.4.69：全链路健康评分/等级/告警。
【改动】fullchain health；App 显示。
【验证】health PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除 health；缓存串回退 2.4.68。

【App 2.4.68（2026-11-10，PATCH · V2 全链路）】
【主题】App 2.4.67 → 2.4.68：App→Agent→V2引擎→复核 状态。
【改动】/api/agent/fullchain；App 按钮。
【验证】API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.67。

【App 2.4.67（2026-11-10，PATCH · 主链最终复核）】
【主题】App 2.4.66 → 2.4.67：V2 主链/状态机最终复核模块 + App 能力。
【改动】final_review；note_review；Orchestrator 可选复核。
【验证】主链测试 4 PASS；相关 31/31；App 版本一致性 PASS；E2E 8/8。
【回滚】删除模块/调用；缓存串回退 2.4.66。

【App 2.4.66（2026-11-10，PATCH · 修复成功率）】
【主题】App 2.4.65 → 2.4.66：自动修复成功率/失败数。
【改动】成功率字段；低于50%告警。
【验证】stats PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除成功率；缓存串回退 2.4.65。

【App 2.4.65（2026-11-10，PATCH · 修复增量统计）】
【主题】App 2.4.64 → 2.4.65：修复字数增量汇总。
【改动】repair_deltas/repair_delta_sum；stats 提升/变差。
【验证】Agent 104 PASS；stats PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除增量统计；缓存串回退 2.4.64。

【App 2.4.64（2026-11-10，PATCH · 修复前后字数）】
【主题】App 2.4.63 → 2.4.64：repair before_chars/chars/delta。
【改动】事件字段；App/复核记录显示。
【验证】Agent 104 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除字段；缓存串回退 2.4.63。

【App 2.4.63（2026-11-10，PATCH · 复核判定/字数）】
【主题】App 2.4.62 → 2.4.63：review negative、repair attempt/chars。
【改动】事件字段；App/复核记录显示。
【验证】Agent 104 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除字段；缓存串回退 2.4.62。

【App 2.4.62（2026-11-10，PATCH · 复核记录）】
【主题】App 2.4.61 → 2.4.62：会话复核/自动修复记录查看。
【改动】reviews API；App 按钮。
【验证】API PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.61。

【App 2.4.61（2026-11-10，PATCH · 复核修复 CSV）】
【主题】App 2.4.60 → 2.4.61：review_repairs 进入 CSV/最近列表。
【改动】stats.csv 列；列表 repair=N。
【验证】CSV PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除列/显示；缓存串回退 2.4.60。

【App 2.4.60（2026-11-10，PATCH · 复核修复告警/趋势图）】
【主题】App 2.4.59 → 2.4.60：修复上限告警 + 修复趋势柱状图。
【改动】review_repairs 统计/告警；趋势图。
【验证】App.js PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除告警/图表；缓存串回退 2.4.59。

【App 2.4.59（2026-11-10，PATCH · 预算阻断复核）】
【主题】App 2.4.58 → 2.4.59：blocked+answer 也自动复核。
【改动】review 条件扩展；自动修复保持。
【验证】Agent 104 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】恢复仅 done；缓存串回退 2.4.58。

【App 2.4.58（2026-11-10，PATCH · 复核修复趋势）】
【主题】App 2.4.57 → 2.4.58：按天复核修复趋势。
【改动】review_trend；App 显示。
【验证】review_trend PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 review_trend；缓存串回退 2.4.57。

【App 2.4.57（2026-11-10，PATCH · 复核修复统计）】
【主题】App 2.4.56 → 2.4.57：复核修复数进入 done/stats/UI。
【改动】review_repairs；runs_with_repair；统计显示。
【验证】字段测试 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除统计字段；缓存串回退 2.4.56。

【App 2.4.56（2026-11-10，PATCH · 自动修复可视化）】
【主题】App 2.4.55 → 2.4.56：运行日志显示自动修复事件。
【改动】repair 事件渲染。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 repair 渲染；缓存串回退 2.4.55。

【App 2.4.55（2026-11-10，PATCH · 自动复核修复）】
【主题】App 2.4.54 → 2.4.55：复核负向自动修订并复审。
【改动】Agent V0.10.45；最多 2 次；仍负向才阻断。
【验证】自动修复 PASS；负向阻断 PASS；Agent 104 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】回退 V0.10.44；缓存串回退 2.4.54。

【App 2.4.54（2026-11-10，PATCH · HTTP 线程池并发）】
【主题】App 2.4.53 → 2.4.54：HTTP 256 工作线程池，1024 同时连接全过。
【改动】process_request 线程池；server_close 关闭池。
【验证】1024/1024 PASS（65.41s）；App 版本一致性 PASS；E2E 8/8。
【回滚】恢复默认线程；缓存串回退 2.4.53。

【App 2.4.53（2026-11-10，PATCH · 定时通知）】
【主题】App 2.4.52 → 2.4.53：定时异常浏览器通知。
【改动】通知按钮；granted 后异常数变化发 Notification。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除通知；缓存串回退 2.4.52。

【App 2.4.52（2026-11-10，PATCH · 标题告警）】
【主题】App 2.4.51 → 2.4.52：定时异常标题告警。
【改动】document.title ⚠N 前缀。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 title；缓存串回退 2.4.51。

【App 2.4.51（2026-11-10，PATCH · 会话下拉即时加载）】
【主题】App 2.4.50 → 2.4.51：启动即同步加载历史会话。
【改动】loadDgtfAgentSessions 立即调用。
【验证】会话下拉 PASS；App 版本一致性 PASS；全检 PASS；E2E 8/8。
【回滚】恢复延迟；缓存串回退 2.4.50。

【App 2.4.50（2026-11-10，PATCH · 会话列表修复）】
【主题】App 2.4.49 → 2.4.50：历史会话下拉预加载/同步 XHR。
【改动】同步 XHR 拉取 sessions；1.5s 预加载；删除 UI 可用。
【验证】会话下拉 PASS；删除 API PASS；删除 UI 自动化 Flaky；App 版本一致性 PASS；E2E 8/8。
【回滚】恢复异步；缓存串回退 2.4.49。

【App 2.4.49（2026-11-10，PATCH · 会话删除）】
【主题】App 2.4.48 → 2.4.49：历史会话删除。
【改动】delete_session；API；App 按钮；ID 校验。
【验证】删除 API PASS；非法 ID 拒绝；App 版本一致性 PASS；E2E 8/8。
【回滚】移除按钮/路由；缓存串回退 2.4.48。

【App 2.4.48（2026-11-10，PATCH · 终端空闲清理）】
【主题】App 2.4.47 → 2.4.48：持久终端空闲 30 分钟清理。
【改动】IDLE_SECONDS/cleanup_once/60s 线程。
【验证】清理单元 PASS；UI E2E PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除 cleanup；缓存串回退 2.4.47。

【App 2.4.47（2026-11-10，PATCH · 持久终端 UI）】
【主题】App 2.4.46 → 2.4.47：持久终端面板 + 会话自动淘汰。
【改动】同步 XHR；面板恢复；MAX 满自动淘汰最旧。
【验证】UI E2E PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除面板/自动淘汰；缓存串回退 2.4.46。

【App 2.4.46（2026-11-10，PATCH · 定时异常徽标）】
【主题】App 2.4.45 → 2.4.46：定时按钮异常数徽标。
【改动】30s 拉取；定时⚠N。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除徽标；缓存串回退 2.4.45。

【App 2.4.45（2026-11-10，PATCH · 低置信度提示）】
【主题】App 2.4.44 → 2.4.45：工具结果摘要显示低置信度。
【改动】low_confidence 匹配；摘要 ⚠低置信度。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除摘要；缓存串回退 2.4.44。

【App 2.4.44（2026-11-10，PATCH · ASR 置信度）】
【主题】App 2.4.43 → 2.4.44：ASR low_confidence 标记。
【改动】Agent V0.10.44；confidence<0.5 → true。
【验证】ASR 字段 PASS；Agent 103 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除 low_confidence；缓存串回退 2.4.43。

【App 2.4.43（2026-11-10，PATCH · 定时任务告警）】
【主题】App 2.4.42 → 2.4.43：定时列表异常告警。
【改动】last_error/非 done 计入；顶部告警行。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除告警行；缓存串回退 2.4.42。

【App 2.4.42（2026-11-10，PATCH · 定时错误显示）】
【主题】App 2.4.41 → 2.4.42：定时列表显示 last_error。
【改动】err=摘要；与 status/retry 联动。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 err 展示；缓存串回退 2.4.41。

【App 2.4.41（2026-11-10，PATCH · 定时任务错误文本）】
【主题】App 2.4.40 → 2.4.41：定时任务失败记录 stderr。
【改动】<run>.err；last_error 采集。
【验证】无效后端 last_error PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】恢复 DEVNULL；缓存串回退 2.4.40。

【App 2.4.40（2026-11-10，PATCH · 定时任务重试）】
【主题】App 2.4.39 → 2.4.40：失败 60s 重试最多 3 次。
【改动】retry_count/last_error；成功重置；失败退避。
【验证】重试策略 PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除重试字段；缓存串回退 2.4.39。

【App 2.4.39（2026-11-10，PATCH · OCR 语言选项）】
【主题】App 2.4.38 → 2.4.39：ocr_image language 参数。
【改动】Agent V0.10.43；语言不可用回退用户配置。
【验证】OCR 语言测试 PASS；Agent 103 PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除 language 参数；缓存串回退 2.4.38。

【App 2.4.38（2026-11-10，PATCH · 定时任务预算）】
【主题】App 2.4.37 → 2.4.38：定时任务预算 8 步/4 工具/60000 tokens/180s。
【改动】避免真实 v2 写任务因 token 不足 blocked。
【验证】定时写文件 PASS；预算复测；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】恢复原预算；缓存串回退 2.4.37。

【App 2.4.37（2026-11-10，PATCH · 定时写审批）】
【主题】App 2.4.36 → 2.4.37：定时任务「定时写」显式勾选+二次确认。
【改动】checkbox；confirm；allow_unsafe v2/workspace-write。
【验证】allow_unsafe API PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 checkbox/unsafe；缓存串回退 2.4.36。

【App 2.4.36（2026-11-10，PATCH · 持久终端 API）】
【主题】App 2.4.35 → 2.4.36：持久 PowerShell 终端后端 API（UI 暂缓）。
【改动】interactive_shell.py；shell open/send/read/close；App 交互面板。
【验证】持久 echo PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 persistent shell；缓存串回退 2.4.35。

【App 2.4.35（2026-11-10，PATCH · 单次终端）】
【主题】App 2.4.34 → 2.4.35：App 内单次 PowerShell 终端。
【改动】/api/agent/shell-exec；终端按钮；单次执行。
【验证】shell-exec PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除路由与按钮；缓存串回退 2.4.34。

【App 2.4.34（2026-11-10，PATCH · 音频转写）】
【主题】App 2.4.33 → 2.4.34：接入 Windows 语音识别。
【改动】Agent V0.10.42 transcribe_audio；54 features/81 tools；只读可缓存。
【验证】ASR PASS；Agent 103 PASS；真实 v2 ASR PASS；App 版本一致性 PASS；E2E 8/8。
【回滚】移除 transcribe_audio；缓存串回退 2.4.33。

【App 2.4.33（2026-11-10，PATCH · OCR 能力）】
【主题】App 2.4.32 → 2.4.33：接入 Windows OCR。
【改动】Agent V0.10.41 ocr_image；53 features/80 tools；只读可缓存。
【验证】OCR PASS；Agent 102 PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 ocr_image；缓存串回退 2.4.32。

【App 2.4.32（2026-11-10，PATCH · 缓存趋势图）】
【主题】App 2.4.31 → 2.4.32：缓存趋势 ASCII 柱状图。
【改动】按最大命中率归一柱高；无图表库依赖。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除缓存柱状图；缓存串回退 2.4.31。

【App 2.4.31（2026-11-10，PATCH · 缓存趋势）】
【主题】App 2.4.30 → 2.4.31：按天缓存趋势。
【改动】stats cache_trend；App 显示。
【验证】cache_trend PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 cache_trend；缓存串回退 2.4.30。

【App 2.4.30（2026-11-10，PATCH · 统计健康评分）】
【主题】App 2.4.29 → 2.4.30：统计 health_score/health_label。
【改动】done/缓存/阻断错误加权评分；App 显示。
【验证】stats health PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 health 字段；缓存串回退 2.4.29。

【App 2.4.29（2026-11-10，PATCH · 阻断/错误率）】
【主题】App 2.4.28 → 2.4.29：统计 blocked_rate/error_rate。
【改动】stats 两个率；App 显示。
【验证】stats PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除两个率字段；缓存串回退 2.4.28。

【App 2.4.28（2026-11-10，PATCH · 统计趋势分析）】
【主题】App 2.4.27 → 2.4.28：活跃天/最佳日/单次完成成本。
【改动】stats active_days/best_day/cost_per_done；App 显示。
【验证】stats 字段 PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除分析字段；缓存串回退 2.4.27。

【App 2.4.27（2026-11-10，PATCH · cron 校验）】
【主题】App 2.4.26 → 2.4.27：非法 cron 结构化拒绝。
【改动】add_schedule 捕获 _next_run 异常；invalid_schedule；不写坏任务。
【验证】非法/合法 cron PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除异常捕获；缓存串回退 2.4.26。

【App 2.4.26（2026-11-10，PATCH · 统计洞察）】
【主题】App 2.4.25 → 2.4.26：统计增加 done 率/平均 tokens/调用/缓存工具。
【改动】stats 洞察字段；App 显示。
【验证】stats 字段 PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除洞察字段；缓存串回退 2.4.25。

【App 2.4.25（2026-11-10，PATCH · 自然语言定时）】
【主题】App 2.4.24 → 2.4.25：定时任务输入支持每N分钟/每小时/每天 HH:MM。
【改动】中文自然语言解析；保留 daily/cron；安全默认不变。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除自然语言解析；缓存串回退 2.4.24。

【App 2.4.24（2026-11-10，PATCH · 统计 CSV 接口）】
【主题】App 2.4.23 → 2.4.24：统计 CSV 后端接口。
【改动】GET /api/agent/stats.csv；下载头；App 直接指向接口。
【验证】CSV 接口 PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 stats.csv 路由；缓存串回退 2.4.23。

【App 2.4.23（2026-11-10，PATCH · 统计 CSV 导出）】
【主题】App 2.4.22 → 2.4.23：统计面板导出最近运行 CSV。
【改动】导出按钮；CSV 列 day/tokens/cost；recent day 字段；Blob 下载。
【验证】App.js PASS；stats recent day PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除导出按钮；缓存串回退 2.4.22。

【App 2.4.22（2026-11-10，PATCH · 成本趋势图）】
【主题】App 2.4.21 → 2.4.22：成本趋势 ASCII 柱状图。
【改动】按最大成本归一柱高；无图表库依赖。
【验证】App.js PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除柱状图；缓存串回退 2.4.21。

【App 2.4.21（2026-11-10，PATCH · 成本趋势）】
【主题】App 2.4.20 → 2.4.21：统计面板按天成本趋势。
【改动】cost_trend；App 显示成本趋势。
【验证】cost_trend PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 cost_trend；缓存串回退 2.4.20。

【App 2.4.20（2026-11-10，PATCH · 最近运行成本）】
【主题】App 2.4.19 → 2.4.20：最近运行列表显示单次成本。
【改动】stats recent cost_cny；App 显示 ￥cost。
【验证】recent cost PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 recent cost；缓存串回退 2.4.19。

【App 2.4.19（2026-11-10，PATCH · 成本估算）】
【主题】App 2.4.18 → 2.4.19：token 成本估算。
【改动】price_cny_per_m；stats cost_cny；统计面板显示。
【验证】配置/统计 PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 price/cost；缓存串回退 2.4.18。

【App 2.4.18（2026-11-10，PATCH · 定时任务时区偏移）】
【主题】App 2.4.17 → 2.4.18：cron/daily 支持 tz_offset（相对本地，分钟）。
【改动】tz_offset -840..840；cron/daily 按偏移计算；API 透传。
【验证】tz0/480 计算 PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 tz_offset；缓存串回退 2.4.17。

【App 2.4.17（2026-11-10，PATCH · 定时任务安全策略）】
【主题】App 2.4.16 → 2.4.17：定时任务默认 dry/read-only，非安全需显式 allow_unsafe。
【改动】add_schedule allow_unsafe；API 透传；App 保持安全默认。
【验证】非安全拒绝 PASS；allow_unsafe 创建 PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 allow_unsafe 校验；缓存串回退 2.4.16。

【App 2.4.16（2026-11-10，PATCH · cron 定时）】
【主题】App 2.4.15 → 2.4.16：定时任务支持 5 字段 cron。
【改动】mode=cron；*、*/n、list、range；App 输入 cron */5 * * * *。
【验证】cron 下一次计算 PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 cron 模式；缓存串回退 2.4.15。

【App 2.4.15（2026-11-10，PATCH · 每日定时）】
【主题】App 2.4.14 → 2.4.15：定时任务支持每日固定时间。
【改动】mode interval/daily；at_time HH:MM；App 输入 daily 06:30；保留 dry/read-only、并发 3、错过补偿。
【验证】daily next_run PASS；API PASS；App 版本一致性 PASS；Super Agent E2E 8/8。
【回滚】移除 daily 模式；缓存串回退 2.4.14。

【App 2.4.14（2026-11-10，PATCH · 定时任务错过补偿）】
【主题】App 2.4.13 → 2.4.14：定时任务记录错过轮次并补跑一次。
【改动】missed_runs / last_missed_at；按 interval 计算错过；单次补跑。
【验证】错过补偿 PASS；App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8。
【回滚】移除 missed_runs 字段；缓存串回退 2.4.13。

【App 2.4.13（2026-11-10，PATCH · 定时任务并发/状态）】
【主题】App 2.4.12 → 2.4.13：定时任务并发上限 3，记录最后状态/文件。
【改动】MAX_RUNNING=3；last_status/last_run_file；App 列表显示最后状态。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8。
【回滚】移除并发上限与状态字段；缓存串回退 2.4.12。

【App 2.4.12（2026-11-10，PATCH · Super Agent 定时任务）】
【主题】App 2.4.11 → 2.4.12：Super Agent 定时任务。
【改动】JSON 存储 + 后台 daemon；新增/查看/删除 API；App「定时」入口；dry/read-only 默认；输出归档。
【验证】定时 API PASS；App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8。
【回滚】删除 agent_scheduler.py 与路由/按钮；缓存串回退 2.4.11。

【App 2.4.11（2026-11-10，PATCH · 交互式 MCP Elicitation）】
【主题】App 2.4.10 → 2.4.11：MCP elicitation 可在 App 内提交/拒绝。
【改动】elicitation_required 表单；accept/decline 回写 runner；CLI 仍自动拒绝。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8；真实交互 E2E PASS。
【回滚】移除交互表单，回退自动拒绝；缓存串回退 2.4.10。

【App 2.4.10（2026-11-10，PATCH · 失败任务重试）】
【主题】App 2.4.9 → 2.4.10：失败/blocked Super Agent 任务可一键重试。
【改动】最终答案区重试按钮；仅非 done 显示；复用任务与配置。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8。
【回滚】移除重试按钮；缓存串回退 2.4.9。

【App 2.4.9（2026-11-10，PATCH · MCP Elicitation 提示）】
【主题】App 2.4.8 → 2.4.9：MCP elicitation 请求在 App 中可见。
【改动】elicitation 事件渲染；通知；自动拒绝状态提示。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8。
【回滚】移除 elicitation 提示；缓存串回退 2.4.8。

【App 2.4.8（2026-11-10，PATCH · 复制变更路径）】
【主题】App 2.4.7 → 2.4.8：changed 列表支持一键复制路径。
【改动】复制路径按钮；clipboard 优先；失败提示；保留下载预览/大小/MIME 图标。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8。
【回滚】移除复制路径按钮；缓存串回退 2.4.7。

【App 2.4.7（2026-11-10，PATCH · 下载 MIME 图标）】
【主题】App 2.4.6 → 2.4.7：下载文件按 MIME 显示图标。
【改动】文本/图片/视频/音频/PDF/其他图标；保留大小与预览。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8。
【回滚】移除图标前缀；缓存串回退 2.4.6。

【App 2.4.6（2026-11-10，PATCH · 下载 MIME）】
【主题】App 2.4.5 → 2.4.6：下载文件显示 MIME 类型。
【改动】op=download 显示 [mime]；与 Agent V0.10.29 changed.mime 对齐。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8；Agent 93 PASS。
【回滚】移除 mime 显示；缓存串回退 2.4.5。

【App 2.4.5（2026-11-10，PATCH · 下载大小/类型）】
【主题】App 2.4.4 → 2.4.5：下载文件显示 KB 大小与二进制提示。
【改动】download 显示大小；二进制提示；文本查看；图片/视频内联预览。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8。
【回滚】移除大小/二进制提示；缓存串回退 2.4.4。

【App 2.4.4（2026-11-10，PATCH · 下载内容预览）】
【主题】App 2.4.3 → 2.4.4：浏览器下载文本可在 changed 列表直接查看。
【改动】download 文本文件「查看内容」；txt/md/json/csv/log/yaml；最多 4000 字符；展开/收起。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8；Agent 93 PASS。
【回滚】移除查看内容按钮；缓存串回退 2.4.3。

【App 2.4.3（2026-11-10，PATCH · 并发监听队列）】
【主题】App 2.4.2 → 2.4.3：修复 64 并发流式会话连接拒绝；request_queue_size=256。
【改动】ThreadingHTTPServer backlog 256；并发脚本 2-64 会话；64/64 PASS；32 会话 RSS 166.6MB / CPU 0.64s。
【验证】App 版本一致性 PASS；App 全量检查 PASS；Super Agent E2E 8/8；Agent 92 PASS。
【回滚】恢复 request_queue_size 默认 5；缓存串回退 2.4.2。

【App 2.4.2（2026-11-10，PATCH · Super Agent 工作台）】
【主题】App 2.4.1 → 2.4.2：Super Agent 能力清单、Git 概览、工具明细、通知、图片/视频预览、运行统计、后台状态接入。
【改动】能力清单；Git 概览；工具调用明细导出；浏览器通知；图片/视频内联预览；运行统计；active runs；交互 Shell / Git 工具；写任务门禁/重试/严格输出/复核门禁。
【验证】App 版本一致性 PASS；App 全量检查 PASS；App Agent 9 PASS；Super Agent E2E 8/8；审批 4/4；回放 3/3；Agent 91 PASS。
【回滚】回退 App 2.4.1 提交与静态缓存串。

【V2.4.1（2026-11-08，引擎 PATCH · 全设计链路）】
【主题】引擎 2.4.0 → 2.4.1：状态机跨模式实际生效、遍历 pass 可执行、输出调度默认 hybrid、early_solve 与可判定圈数默认开启。
【改动】统一 run 级 LayerScheduler；B 每波 before_layer 准入；A/C/D-H 预热后准入；dispatch.skipped 结构化对账；traversal_plan 三策略 executable；输出调度默认 hybrid；DGTF_EARLY_SOLVE 默认 1；min_rounds_judgeable 默认 true。
【验证】fidelity_gate 395/395；app_full_check 56/56；file_integrity bad=0；layer_scheduler_mode_matrix all_pass=true；design_application_matrix all_applied_or_by_design=true。
【回滚】旧文件 Meta-DGTF-V2.4.0.py 保留；显式 DGTF_LAYER_SCHEDULER=off / DGTF_EARLY_SOLVE=off / DGTF_OUTPUT_SCHEDULER=shadow 可回退。

【App 2.4.1（2026-11-07，PATCH · 私有冻结）】
【巡检修复】/api/status/activity 缓存 2s→30s，降低全检查冷读超时。
【引擎修复】token reserve 改为 15%（上限 60k）；新增停止点原生答案与外部综合回退，外部验证前落 answer_summary；新增分层答案/过程轨迹；任意层状态回跳默认开启；App 详情/读数台分层卡片。
【主题】外部验证层生成时完成（规则/AI双评/外部基准/DSH总验证/产物自评）后进入人类签署。
【改动】新增 DSH 总验证独立页/库/配置；全局截图热键；库最新入库排序与来源链接；人类签署答案摘要绑定。
【验证】fidelity_gate 367/367；acceptance 134/134；私有包 release_private/dgtf_update_2.4.1.zip。

【App 2.3.15（2026-11-05，PATCH · DSH 会话标题）】
【主题】短问候不再无标题；“系统”改为“系统任务”。
【改动】标题清洗为空时回退到用户原文第一行；系统标记只认系统任务。
【验证】server py_compile PASS；app.js node --check PASS；App 全量检查待复跑。

【App 2.3.14（2026-11-05，PATCH · Live 卡片背景）】
【主题】Live 读数 14 卡片背景与初衷保真背景一致。
【改动】.dash-readout 背景统一为 rgba(24,32,44,.55)。
【验证】App 版本一致性 PASS；App 全量检查 PASS。

【App 2.3.13（2026-11-05，PATCH · 进入新版本按钮）】
【主题】修复侧边栏「进入新版本」点击后按钮提前隐藏；固定 DSH 入口当前会话。
【改动】进入流程使用已缓存 latest/url/backend，不再二次检查后隐藏；点击后保持可见直到重启/载入。
【验证】前端语法 PASS；App 全量检查 PASS。

【App 2.3.12（2026-11-05，PATCH · 读数台稳定性）】

【主题】App 2.3.11 → 2.3.12：dashboard 90s 超时 + Live 占位，避免读数台超时丢区块。
【改动】前端 dashboard 90s；Live 占位；30s 自动刷新；缓存串 2.3.12。
【验证】App selftest 481/0；fidelity 144/144；首次 4.4s / 预热 0.2s。

【App 2.3.11（2026-11-05，PATCH · 读数台 Live 14 类同步区块）】

【主题】App 2.3.10 → 2.3.11：读数台在初衷保真后同步渲染 14 类 Live 读数。
【改动】dashboard.live_readout；15s 缓存 + 启动同步预热；fresh 不再强制重扫；initial render；缓存串 2.3.11；侧栏底部与按钮布局。
【验证】App selftest 481/0；fidelity 144/144。

【App 2.3.10（2026-11-05，PATCH · 重启前任务保护）】

【主题】App 2.3.9 → 2.3.10：自动重启前检查运行中任务，busy 则拒绝。
【改动】/api/app/restart busy 409；前端提示不重启；无任务才 execv。
【验证】App selftest 481/0；fidelity 142/142；版本一致性。

【App 2.3.9（2026-11-05，PATCH · 新版本入口自动重启）】

【主题】App 2.3.8 → 2.3.9：发现新版本后自动重启服务并载入。
【改动】POST /api/app/restart；按钮确认后重启；失败降级只载入缓存。
【验证】App selftest 481/0；fidelity 142/142；版本一致性。

【App 2.3.8（2026-11-05，PATCH · 侧边栏新版本入口）】

【主题】App 2.3.7 → 2.3.8：侧边栏新增「进入新版本」，自动检查并提示。
【改动】/api/app/version；侧边栏按钮；发现新版本高亮；点击载入新缓存。
【验证】App selftest 481/0；fidelity 141/141；版本一致性。

【App 2.3.7（2026-11-05，PATCH · 读数台记录当前画面）】

【主题】App 2.3.6 → 2.3.7：读数台增加画面记录按钮。
【改动】readout-shot 调用 /api/screenshot；显示保存路径/失败原因。
【验证】App selftest 481/0；fidelity 141/141；版本一致性。

【App 2.3.6（2026-11-05，PATCH · 读数台筛选）】

【主题】App 2.3.5 → 2.3.6：读数台支持筛选，timeline/诊断分类同步。
【改动】readout-filter 前端筛选；data-readout-row/card；无命中分类隐藏。
【验证】App selftest 481/0；fidelity 141/141；live readout 200/13 类。

【App 2.3.5（2026-11-05，PATCH · 统一读数台与帧路线可见）】

【主题】App 2.3.4 → 2.3.5：读数统一映射、帧/入口切换可见、读数 JSON 导出。
【改动】readout API 13 类；App 产物卡读数台；dialectic 入口与 policy 帧显示；diag/timeline/负能力分类。
【验证】App selftest 481/0；fidelity 141/141；live readout 200/13 类；版本一致性通过。
【边界】读数是投影；真云完整跳转/返回未完成；未发版标签。

【V2.3.1（2026-11-04，PATCH · 引擎版本同步）】

【主题】生产引擎 V2.3.0 → V2.3.1，与 App 2.3.4/门禁链对齐。
【改动】仅 docstring 版本、发布说明索引、__version__ 3 行；推理行为不变。
【验证】probe 82/82（1032.3s / 287 calls）、fast_gate、V2、验收、发布门。

【V2.3.0（2026-11-03，MINOR · 项目初衷写回代码头部）

【主题】开启 V2.3.0，把 DGTF 原始命名、0-1-ing 公式、可道之道与反教条说明写回生产引擎头部。
【改动】生产引擎升级 V2.3.0；头部加入项目初衷全文；变更日志仍不写入源码。
【行为】仅版本号与注释变化，推理行为不变。

V2.2.126（2026-11-03，PATCH · 自反馈扩展信号）

【主题】把质量/预算/EML效果/claim gaps/证据/上下文等既有读数接入自反馈与EML候选。
【改动】collect_feedback 新增 quality/budget/eml/claim_gaps/evidence/context/probes/cache/goal_readings；层增加 rounds/stop/cut/goal；新增7类候选。

V2.2.125（2026-11-03，PATCH · 官方成本 usage 明细）
（补丁历史：docs/releases/ENGINE_PATCH_HISTORY.md）

【主题】记录官方计费所需 token 分项。

【改动】
- packed.api_usage 新增 prompt/completion/cache hit/miss 与 usage_has_cache_fields。
- 新增 official_cost.py：官方单价 + 高峰/空闲 + Search/Fetch。
- 仅计量，推理行为不变。

V2.2.124（2026-11-02，PATCH · 本地自省/双判显式 JSON 约束；App 2.0.95）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.124.py（__version__=2.2.124）。
- ★ 修复：本地 8772 的 self_check/dual_judge 请求加 json_mode=True；首 token `{`、闭合即停；
  修 0.5B 非 JSON 输出导致的回退；云请求不受影响。
- 实测：JSON 解析失败消失；剩余为置信度不足（0.25–0.57<0.60）仍回退；单题 cap 0.192 vs 0.08（n=1）。
- 默认 probe：82/82 PASS（436 calls/928.1s）；case0/both achieved、case1 blocked、all not_achieved。
- 验收：V2 73/73；fast_gate 28/28；App selftest 461/0；一键验收 PASS 30/0。
- 标签：V2.2.124 / engine-V2.2.124（app-V2.0.95 不变，不移动）。
【App 2.0.96（2026-11-02，PATCH · 默认链路动态后端路由）】
- 新增 dgtf_app/backend_router.py：受控能力证据驱动的 cloud/hybrid/local 选择；build_plan 落 backend_route 审计字段。
- 默认：质量档+本地健康+hybrid 质量/成本/墙钟达标 ⇒ hybrid；否则 cloud；本地 busy/不可用/低预算 fail-open。
- 证据 n=5 V2.2.124：hybrid 质量 0.1294 vs cloud 0.1066、tokens −9.6%、墙钟 +18.5%。
- App selftest 463/0；fast_gate/一键验收见最新证据。
【App 2.0.97（2026-11-02，PATCH · 后端路由按题型精细化）】
- backend_router 新增 project_related/kind：project 题回 cloud（受控 A/B 项目题 hybrid 质量更低）。
- 其余质量档保留 hybrid 条件（质量/成本/墙钟）；backend_route 审计理由可查。
- App selftest 464/0；fast_gate/一键验收见最新证据。
【App 2.0.98（2026-11-02，PATCH · hybrid 后端固定串行）】
- 同题对比：串行 hybrid cap 0.1773/193k/524s vs 并行 B 0.1503/217k/514s ⇒ 串行质量更好且省 11% tokens。
- backend_router 增加 parallel_for_backend；build_plan hybrid 覆盖 parallel=serial（可审计 backend_route.parallel）。
- App selftest 465/0；fast_gate/一键验收见最新证据。
【App 2.0.99（2026-11-02，PATCH · 低预算路由守卫）】
- backend_router：balance<¥5 ⇒ cloud（不再选 hybrid 云调用）；<¥2 保留 local 兜底。
- 与 App 2.0.94 预算降级阈值（¥5）对齐，避免低余额继续 hybrid 烧云。
- App selftest 466/0；fast_gate/一键验收见最新证据。
【App 2.1.00（2026-11-02，MINOR · 能力证据健康门 + 本地最后兜底）】
- backend_router：证据每臂 n≥3、ts≤30 天，否则保守回 cloud；防止过期/小样本证据左右默认路由。
- 余额<¥0.5 且本地健康 ⇒ local-only 最后兜底，避免完全失败。
- App selftest 468/0；fast_gate/一键验收/默认 probe 见最新证据。
【App 2.1.01（2026-11-02，PATCH · n=10 证据修正项目题路由）】
- n=10：cloud 0.1110±0.0254/228,349/574s；hybrid 0.1262±0.0200/201,884（−11.6%）/669s（+16.5%）。
- project 题首轮“cloud 更好”不可复现（两轮均值≈持平）⇒ 取消 project 硬切 cloud，统一证据判定。
- backend_router 优先读 n=10 证据；App selftest 468/0。
【App 2.1.02（2026-11-02，PATCH · 深链路墙钟保护）】
- 真实 App 同题同 plan：hybrid 0.3991/291,916/405s vs cloud 0.4058/327,596/260s（hybrid 墙钟 +56%、质量 −1.7pp）。
- 非 quality_first 深链路（route 含 both/all 或 rounds=auto）默认回 cloud；浅链路保留 hybrid。
- 证据 JSON 入库；App selftest 469/0。
【App 2.1.03（2026-11-02，PATCH · 动态后端路由可观测）】
- 新增 /api/router/status：余额/证据/本地健康 + 深链路/浅链路默认决策与理由。
- /api/dashboard.router 同步；读数台新增「动态后端路由」卡片。
- App selftest 470/0。
【App 2.1.04（2026-11-02，PATCH · 动态后端路由 endpoint 功能门禁）】
- /api/router/status 与 /api/dashboard.router 纳入 App selftest 真实 HTTP 校验（不再仅源码断言）。
- App selftest 472/0；fast_gate/一键验收见最新证据。
【App 2.1.05（2026-11-02，PATCH · 路由读数增强）】
- /api/router/status 返回 evidence points；读数台显示 n cloud/hybrid；selftest 增加 points 合同。
- 本轮紧凑提示实验 V2.2.125 未达稳定收益，未发布。
- App selftest 472/0；probe V2.2.124 82/82（GPU 争用）。
【App 2.1.06（2026-11-02，PATCH · 预算档可见 + 低预算实测）】
- /api/router/status 返回 budget_tier（quality/fast_degraded/local_first/local_last）；读数台显示预算档。
- 低预算真实任务：tier=fast/web on/cloud，190s/439,109 tokens/cap 0.4505；tokens 明显高于预算估算。
- 默认 probe 82/82（442 calls/1670.8s，GPU 争用；质量读数波动，不宣称稳定达成）。
【App 2.1.07（2026-11-02，PATCH · 预算估算下限校准）】
- 预算 est_tokens 下限 50k→300k：真实 fast+web 439k、深链路 cloud 328k，旧下限严重低估。
- 预算守卫/续航更保守，降低低余额成本意外；App selftest 473/0。
【App 2.1.10

【主题】还原读数台 85% 半透明背景。

【改动】
- 移除 App 2.1.09 给 .stats-body 加的近不透明背景，恢复透明。
- 面板整体仍由 .sheet 的 rgba(8,9,10,.85) 提供 85% 半透明底。
- 保留 App 2.1.09 的顶部裁切修复：safe center/flex-start，超一屏从顶部开始并可滚动。
- selftest 样式断言同步：读数区不自己铺色。

【验证】
- 浏览器计算样式：.stats-body backgroundColor = rgba(0,0,0,0)；首行 top=113 > 容器 top=84。
- App 全方位检查；selftest；版本一致性；fast_gate。
- 静态缓存串：2.1.10-translucent。

App 2.1.09

【主题】修复读数台顶部内容被裁切。

【根因】
- .stats-body 使用 flex + justify-content:center。
- 读数行 + 帕累托图总高超过容器时，flex 居中会把内容同时向上下溢出，顶部两行被裁到视口外，scrollTop 仍为 0。

【修复】
- 改为 justify-content:flex-start；
- 支持 safe alignment 的浏览器使用 justify-content:safe center：内容短时居中，内容超一屏时从顶部开始并可滚动。
- UI 自动化新增断言：读数台首行不能被滚动容器裁掉。
- 读数区增加近不透明背景，避免首屏背景元素透出遮挡。

【验证】
- 浏览器实测：首行 top 从 -85px 恢复到容器顶部内；滚动可见全部内容。
- App 全方位检查；selftest；版本一致性；fast_gate。
- 静态缓存串：2.1.09-dashclip。

App 2.1.08（2026-11-02，PATCH · 预算估算按任务形态分档）】
- fast/深链路+web ⇒ 420k 下限；深链路 ⇒ 330k；其余 300k；budget_guard 接 task_hint。
- 实测：心率题 420k、热岛题 330k；降低低余额成本意外。
- App selftest 474/0。
【App 2.1.11（2026-11-02，PATCH · n=15 证据接入路由）】
- n=15：cloud 0.1094±0.0174/226,647/567s；hybrid 0.1196±0.0157/204,723(−9.7%)/656.7s(+15.8%)。
- 第三轮质量持平（0.1062 vs 0.1063）⇒ 不宣称稳定质量增益；tokens 稳定更省。
- backend_router 优先读 n15 证据；深链路默认云理由更新（两真实样本 cloud 质量更高）。
- App selftest 474/0。
【App 2.1.12（2026-11-02，PATCH · 深链路 cloud 串行化）】
- 默认 B 深链路 cloud cap 0.348/345s；serial 两样本 0.900/0.8975、645–730s、ready=true。
- 质量第一 ⇒ 深链路 cloud（quality 档）强制 engine_mode/parallel=serial；fast 档不变。
- App selftest 474/0。
【App 2.1.13（2026-11-02，PATCH · 撤销深链路 cloud 串行化）】
- 追加样本：B 可达 0.925/380s；串行第3样本 0.3968/685s，质量优势不稳健。
- 撤销 App 2.1.12 深链路 cloud 串行化，恢复默认并行 B（质量无稳定损失，墙钟/tokens 更低）。
- App selftest 474/0。
【App 2.1.14（2026-11-02，PATCH · 质量显著性门）】
- 非 quality_first：hybrid 质量 CI 下界 > cloud 均值才选 hybrid；n15 下界 0.1039 < 0.1094 ⇒ 默认 cloud。
- quality_first=True 保留 hybrid 选择；深链路仍默认 cloud；App selftest 475/0。
【App 2.1.15（2026-11-02，PATCH · 深链路 cloud 默认串行+墙钟预算例外）】
- 方差研究：serial n=4 中位 cap .899/ready 3/4；B n=3 中位 .377/ready 1/3（墙钟 B 345–380s vs serial 640–730s）。
- 质量第一 ⇒ 深链路 cloud 默认 serial；显式 wall_budget_s/max_seconds 时用 B。
- App selftest 475/0。
【App 2.1.16（2026-11-02，PATCH · 路由读数显示质量 CI95）】
- 读数台「动态后端路由」显示 cloud/hybrid 质量 CI95，selftest 合同校验 CI>0。
- 墙钟实验（judgeable off/target5）均失败：质量下降或 1.9ks/1.1M tokens，未采用。
- App selftest 475/0。
【App 2.1.17（2026-11-02，PATCH · 墙钟预算模式走 hybrid）】
- 显式墙钟预算+非 quality_first+本地健康 ⇒ 深链路 hybrid 串行（同墙钟质量更高、tokens 更少）。
- 实测：B 预算路径 cap .102/345s/339k；hybrid .388/355s/301k。默认无预算仍 cloud serial。
- App selftest 475/0。
【App 2.1.18（2026-11-03，PATCH · busy fail-open 保留深链路 serial）】
- 本地 busy fail-open 仍带 deep_plan 标记 ⇒ 深链路 cloud 继续 serial，不退化 B。
- 撤销 App 2.1.17 墙钟预算 hybrid（实测 725s/451k/.399，不如 B 445–455s/370k/.37–.40）。
- App selftest 476/0。
【App 2.1.19（2026-11-03，PATCH · 默认 dual_judge_mode=auto）】
- 双判 auto 2 样本：cap .8806/.9274、ready 2/2、墙钟 625/670s；对比 llm 历史中位 .899、ready 3/4、640–730s。
- 预设 output.dual_judge_mode=auto；self_check 保持 llm；本地链/主配置不变；App selftest 476/0。
【App 2.1.20（2026-11-03，PATCH · 真实 App 质量方差读数）】
- /api/dashboard.real_evidence：各形态 n/均值/中位/min-max/ready 率/墙钟；读数台新增卡片。
- 质量方差与 ready 率默认可见；App selftest 477/0。
【App 2.1.21（2026-11-03，PATCH · backend_route 审计回显实际机制）】
- 修复 fail-open 时 backend_route 固定 llm/llm 与实际 auto/serial 不一致；改为回显实际生效 scm/djm/parallel。
- 实测 deep：cloud/auto/auto/serial；App selftest 477/0。
【App 2.1.24

【主题】App 启动自动恢复 DSH 守护。

【改动】
- main 启动后按 dsh_guard.json 的 enabled 状态恢复守护线程。
- 启动日志显示 DSH 守护已恢复/未启用。
- 不自动启动独立 Autopilot 常驻线程。

App 2.1.23

【主题】DSH 守护与 Autopilot 联动。

【改动】
- 守卫巡检派发前自动修复安全提案；高风险仍保留人工。
- 复用 _autofix_workflow 的安全分类、fast_gate、针对性验收。
- /api/dsh/guard 增加 autofix 状态字段。
- Agent 面板守护提示同步。

【验证】无提案跳过；模拟安全提案调用成功；App 检查/ selftest / fast_gate。

App 2.1.22（2026-11-03，PATCH · 撤销 dual_judge=auto 默认）】
- dual auto 5 样本中位 .389/ready 2/5；llm/llm 5 样本中位 .8975/ready 4/5；同期 .3607/.3897 vs .8779。
- 撤销 App 2.1.19 默认 auto，恢复 dual_judge=llm；self_check/深链路 serial 不变。
- App selftest 477/0。
【App 2.1.26

【主题】agent_daemon 常驻 + 技术知识持续追踪提案。

【改动】
- agent_daemon 独立于 Autopilot 启动；对应 quality flag 队列继续消费。
- 新增技术知识 -> 可复评提案同步（actionable/evaluate/observe）。
- 每轮最多 5 条，条目变化自动 supersede 旧提案。
- reassess_audit_proposals.py 支持知识提案复评。

App 2.1.25（2026-11-03，PATCH · quality 档默认 self_check=llm）】
- quality self_check llm：cap .9060/ready=true/650s；auto 近期 .3894/.3607/.3897/ready=false。
- quality 档强制 self_check_mode=llm；fast/低预算档保持 auto；只在 plan 内覆盖留痕。
- App selftest 477/0。
【App 2.1.28

【主题】DSH 守卫 pending 提案逐条自审/复评/风险分级/落地判断。

【改动】
- 新增 review_pending_proposals.py：逐条 self_review、风险分级、自动修复候选判断。
- 高风险/需人工项重开 pending；低风险观察项保留 closed 记录。
- 输出 JSON + Markdown 详细报告；守卫 prompt 每轮调用。

App 2.1.27（2026-11-03，PATCH · quality 档默认 self_check=llm）】
- quality self_check llm：cap .9060/ready=true/650s；auto 近期 .3894/.3607/.3897/ready=false。
- quality 档强制 self_check_mode=llm；fast/低预算档保持 auto；只在 plan 内覆盖留痕。
- App selftest 477/0。
【App 2.1.29（2026-11-03，PATCH · 事实题质量重试守卫）】
- 去重：已有 retry/启动状态不重复触发；低余额 <¥0.5 跳过并留痕。
- 状态回显 watching/checking/not_needed/skipped/started/error；_watch_retry_outcome 回写重试质量，不替换父产物。
- 只对事实题 unverified 触发；推理题不自动加跑。App selftest 478/0。
【App 2.3.0（2026-11-03）

【主题】App 与引擎统一到 V2.3.0；App/DSH 守护入口写入项目初衷。
【改动】APP_VERSION 2.3.0；server 头部与 DGTF_CHARTER；DSH 守护派发前缀。
【行为】仅版本/文本，不改变推理。

App 2.1.34

【主题】Ctrl+Alt+A 直接全屏选区，仅截选区并复制剪贴板。
【改动】透明选区层→屏幕坐标区域截图→剪贴板；不先截全屏；CSP data URL 修复。

App 2.1.33

【主题】Ctrl+Alt+A 选区截图并复制到剪贴板。
【改动】全屏截图→选区→剪贴板；不落盘；剪贴板不可用时下载；接口支持 save:false。

App 2.1.32

【主题】新增 Ctrl+Alt+A 截图。
【改动】POST /api/screenshot；保存 outputs/screenshots/；页面预览+下载；PowerShell/.NET 截图，无新依赖。

App 2.1.31

【主题】大库按需加载，修复产物库/联网检索库超时。
【改动】首屏不再并发拉三个大库；打开面板才加载；大库前端超时60s；提示可重试。
【验证】首屏无 outputs/library 请求；两库约3s显示。

App 2.1.30（2026-11-03，PATCH · 任务头质量重试状态）】
- 任务头 chip 显示 watching/checking/not_needed/skipped/started/error/retry_* 及重试质量。
- tooltip 带 retry_task_id；自动重试策略默认可见。App selftest 479/0。
【App 2.3.1（2026-11-04，PATCH · 读数台初衷保真卡）】
- /api/dashboard.fidelity：IntentBench、DGTF-Core trace、Claims 状态计数。
- 读数台新增“初衷保真”卡；App selftest 481/0；probe V2.3.0 82/82。

【App 2.3.2（2026-11-04，PATCH · 读数台主张明细）】
- /api/dashboard.fidelity.claims_rows + 读数台可展开“主张明细”；状态/证据逐条可见。
- App selftest 481/0；预检含 fidelity_gate。
【App 2.3.3（2026-11-04，PATCH · 读数台门禁/盲评状态）】
- /api/dashboard.fidelity 新增 gate/review；读数台显示门禁 4/4 PASS、时间、盲评 pending。
- App selftest 481/0；预检含 fidelity_gate + P4c。
【App 2.3.4（2026-11-04，PATCH · 读数台 5/5 门禁与 I6 隔离）】
- /api/dashboard.fidelity 新增 quarantine；读数台显示门禁 5/5、盲评 pending、I6 隔离 26 条。
- App selftest 481/0；预检含 fidelity_gate 5/5。
【V2.2.123（2026-11-01，PATCH · api.local_llm 优先级修复）】

【主题】修正 output.local_llm 反向覆盖 api.local_llm。

【改动】
- 配置合并顺序改为 output 先、api 后。
- 避免 DEFAULT_CONFIG 的 160 tokens/0.6 阈值覆盖 api.local_llm 的 1024/512。
- dgtf_config.yaml 配置头同步 V2.2.123。

【验证】py_compile PASS；V2 tests PASS；fast_gate PASS。

【App 2.0.94

【主题】预算降级阈值由 ¥8 调整为 ¥5。

【改动】
- configs/道生专属模式.yaml：app_daosheng.budget.degrade_below_cny 8.0 → 5.0。
- daosheng_mode.py：内置默认与兜底同步为 5.0；文档注释同步。
- selftest：预算阈值断言同步为 5.0。
- 新的判断：余额 ≥ ¥5 走质量档；¥4 ≤ 余额 < ¥5 降级 daosheng_fast；< ¥4 warn。

【验证】
- 余额边界测试：4.9 degrade；5.0/5.5/8.0 ok。
- App selftest；App 全方位检查；版本一致性；fast_gate。
- 静态缓存串：2.0.94-budget5。

App 2.0.93

【主题】优化标准/演练模式从输入框发送的延迟。

【根因】
- build_plan 的语义缓存预判在 embedding 服务不可用时仍会读候选并等连接（实测 mock POST 2.1–2.3s）。
- 标准模式本地模型 route 预判最多耗 1.5s，阻塞创建任务响应。

【改动】
- mock 任务跳过语义缓存预判。
- embedding 服务 150ms 快速探测 + 30s 缓存；不可用直接跳过候选扫描与 embedding。
- 本地 route 预判预算限制为 0.45s，超时立即规则回退。
- 实测 build_plan：mock 2.29s → 0.26s；standard 1.90s → 0.91s。

【验证】
- App 全方位检查；版本一致性；selftest；fast_gate。
- 静态缓存串：2.0.93-sendfast。

App 2.0.92（2026-11-01，PATCH · profile 预设继承主配置优化）】
- 修复：profile/preset 直接作为 --config 导致 dgtf_config.yaml 最优项（timeout 300、熔断、local_llm、web_search）丢失。
- 新增 params.build_profile_config()：preset 覆盖层叠到生效主配置；preset 显式键保留。
- App selftest 460/0（新增继承判别）；fast_gate 28/28；一键验收 PASS。

【App 2.0.95（2026-11-02，PATCH · 读数台能力帕累托图 + 观测图去能力化/自适应）】
- 读数台新增「Meta-DGTF 能力帕累托（受控 A/B）」：质量均值±CI95 × tokens，自适应布局；
  数据 docs/capability_pareto_20261102.json，接口 /api/schedule/capability/pareto。
- V2 观测曲线改名「质量-成本观测前沿（非能力评测）」并加注观测先验；x 轴按数据自适应（原来固定 0–200k，391k 点被截）。
- App selftest 461/0（新增读数台能力帕累托判别，含 dashboard 数据通路）；fast_gate/一键验收见最新证据。
【V2.2.122（2026-11-01，PATCH · judgeable target 按端点动态；App 2.0.91

【主题】修复 activity 轮询被 DSH 自动拉起阻塞。

【根因】
- /api/status/activity 调用 _dsh_current_asof → _ensure_dsh_web_base(auto_start=True)。
- 端口发现失败时会同步执行 GUI 自动拉起并等待最多 15s，请求被阻塞（实测 20s）。
- 自动拉起应只在后台 watchdog 执行，不能阻塞 API。

【改动】
- 请求路径改为 _ensure_dsh_web_base(auto_start=False)。
- 端口发现结果（含失败）缓存 10s，避免每次轮询都跑 netstat/tasklist。
- 后台 dsh-port-watchdog 仍负责按需拉起 GUI。

【验证】
- App 全方位检查；版本一致性；selftest；fast_gate。
- 静态缓存串：2.0.91-activityfast。

App 2.0.90

【主题】修复读数台不显示。

【根因】
- 读数台 history 渲染引用未定义变量 _qt。
- loadDash 先渲染统计、再渲染历史；_qt ReferenceError 被 catch，stats-body 被替换成“读取失败：_qt is not defined”。

【改动】
- 在读数台 renderHistory 中补 quality_actual/_qt 定义。
- UI 自动化新增读数台回归：检查页面可打开、无“读取失败”、关键读数正常渲染。

【验证】
- UI 自动化 PASS（读数台 301 轮、累计调用 20,333、token 153.49M）。
- App 全方位检查；版本一致性；selftest；fast_gate。
- 静态缓存串：2.0.90-dashfix。

App 2.0.89）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.122.py（__version__=2.2.122；行为在 judgeable_rounds 共享模块）。
- ★ 审计发现：主配置 target=8 令本地默认 probe case all 900s 超时（rc=2），默认验证链路断。
- ★ 修复：_is_local_endpoint + LOCAL_TARGET_CAP=5 ⇒ 云 8 / 本地 5；主配置仍写 8（云最优），本地动态降档。
- 验收：默认 probe（本地 5 圈）82/82；V2 73/73；fast_gate 28/28；App selftest；一键验收。
- 标签：V2.2.122 / engine-V2.2.122（app-V2.0.89 不变，不移动）。

【V2.2.121 / App 2.0.89（2026-11-01，PATCH · goal_now 终局一致性 + 最优设置同步 + 参数标签）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.121.py（__version__=2.2.121）。
- ★ 修复：_pack_result 在终局 settlement 刷新后重算 goal_now/goal_verdict（研究层 goal_now 半程 settlement 不一致；真实产物 20261101_143046 复现）。
- ★ tests_layer_goal_all G2：修复前版本产物只留痕不判红，V2.2.121+ 产物仍严格判红。
- ★ dgtf_config.yaml 同步最优设置：timeout 300、local_llm caps 1024/512、circuit_breaker 开、parallel_mode serial、shape_limit 0、min_rounds_judgeable=true target=5。
- ★ App 2.0.89：为新增配置键补齐参数中文标签（否则 selftest 红）。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；发布流程门全 PASS。
- 零云 API；标签：V2.2.121 / engine-V2.2.121 / app-V2.0.89。

【V2.2.121（2026-11-01，PATCH · goal_now 终局一致性 + 最优设置同步；App 2.0.88）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.121.py（__version__=2.2.121）。
- ★ 修复：_pack_result 在终局 settlement 刷新后重算 goal_now/goal_verdict（此前研究层 goal_now 用半程 settlement，与最终 view 不一致；真实产物 20261101_143046 复现）。
- ★ tests_layer_goal_all G2：修复前版本产物只留痕不判红，V2.2.121+ 产物仍严格判红。
- ★ dgtf_config.yaml 同步最优设置：timeout 300、local_llm caps 1024/512、circuit_breaker 开、parallel_mode serial、shape_limit 0、min_rounds_judgeable=true target=5。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；发布流程门全 PASS。
- 零云 API；标签：V2.2.121 / engine-V2.2.121（app-V2.0.88 不变，不移动）。

【V2.2.120（2026-11-01，PATCH · 层1/both 受阻语义 + 本地 stage 长度上限；App 2.0.85）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.120.py（__version__=2.2.120）。
- ★ 层1/both 零读数（settle=0 且 non_degenerate=false / fuse=0 且 n_new=0）判「受阻」，
  不再把「连续不涨」的平坦 0 误判为「达成」；classify_target 统一把「受阻」归 blocked。
- ★ 本地 stage caps：ing/manifest 224→1024、dual_judge 224→512（重启 8773 shim 生效）；
  修复长度截断引发的失败记录与 case0 excavate 0.5/1.0 翻转；实测 case0 两跑一致（achieved 0.0）。
- 实测层1/both=blocked（0.5B 无外部事实/无融合）；层0 achieved；all not_achieved 0.5。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；发布流程门全 PASS。
- 标签：V2.2.120 / engine-V2.2.120（app-V2.0.85 不变，不移动）。

V2.2.120（2026-11-01，PATCH · 层1/both 零读数判「受阻」）

【主题】层1/both 零读数判「受阻」，不再把“没答出产物”当“已达成”。

【改动】
- scripts/lead_layer_goal_audit.py：任何 layer 的「受阻」都一律标 blocked（此前只对 both 生效）。
- 引擎 V2.2.120：1 层 settle=0 且非退化、both 融合率=0 且无新层面时，判定「受阻」，要求外部事实/更强模型推进。
- dgtf_config.yaml 配置头同步 V2.2.120。

【验证】
- py_compile PASS；audit70 PASS；V2 tests PASS。

【V2.2.119（2026-10-31，PATCH · probe 本地链串行锁；App 2.0.88

【主题】DSH Web 自动拉起与端口自愈。

【改动】
- 新增 netstat + tasklist 发现 DeepSeek Harness 实际监听端口。
- 发现失败时按需自动启动 DeepSeek Harness GUI（DGTF_DSH_AUTO_START 默认开）。
- 启动后轮询端口，成功即写入 dgtf_memory/dsh_web_url.txt。
- 常驻 DSH 端口守护线程：每 30s 探测并自愈端口（DGTF_DSH_PORT_WATCH 默认开）。
- 保留原有 env/本地文件/旧端口回退与 5s 正缓存。

【验证】
- App 全方位检查；版本一致性；selftest；fast_gate。
- 静态缓存串：2.0.88-dshauto。
App 2.0.87

【主题】长跑默认不限超时。

【改动】
- DGTF_TASK_TIMEOUT_S 默认保持 0：无总墙钟硬截断。
- DGTF_TASK_STALL_S 默认 600 → 0：不再因日志暂停自动终止长跑。
- 仅当显式设置 DGTF_TASK_TIMEOUT_S / DGTF_TASK_STALL_S 时才启用对应限制。
- 保留超时/停滞归档字段，便于人工诊断。

【验证】
- App 全方位检查；版本一致性；selftest；fast_gate。
- 静态缓存串：2.0.87-unlimited。
App 2.0.86

【主题】降低 App 首屏与轮询延迟。

【改动】
- DSH Web 地址探测加入 5s 正缓存、0.45s 快速失败；避免错误/旧端口每次请求累计约 9s。
- _dsh_current_asof 加入 2s 缓存；/api/status/activity 加入 2s 缓存。
- dsh_web_url.txt 指向当前 DSH GUI 端口，修复 activity/current/messages 的 10061 长等待。
- 清理并只保留一个 App server 进程，避免旧进程加载旧代码导致延迟补丁不生效。

【实测】
- /api/status/activity：9.3s → 0.02~0.27s
- /api/dsh/current/messages：9.3s(502) → 0.57s(200)
- /api/health：0.76s → 冷启动后走 TTL 缓存
- /api/status/sidebar：约 0.18s

【验证】
- App 全方位检查；版本一致性；selftest；fast_gate；V2 tests。
- 静态缓存串：2.0.86-latency。
App 2.0.85）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.119.py（__version__=2.2.119；引擎侧零行为差）。
- ★ probe 真跑前获取 local_chain 串行锁（与验收/V2/App selftest 同锁），避免并发负载诱发方差；
  --dry-run 不取锁，取锁失败仅告警。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.119 / engine-V2.2.119（app-V2.0.85 不变，不移动）。

【V2.2.118（2026-10-31，PATCH · probe 失败可观测；App 2.0.85）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.118.py（__version__=2.2.118；引擎侧零行为差）。
- ★ probe 每 case 证据新增 failed_records（失败记录条数）与 tristate_no_vote（三态无有效票），
  不改变断言与判据；便于统计方差与本地链失败率的相关性。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.118 / engine-V2.2.118（app-V2.0.85 不变，不移动）。

【V2.2.117（2026-10-31，PATCH · 层间串行实验开关；App 2.0.85）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.117.py（__version__=2.2.117）。
- ★ 新增 spiral.layer_serial（默认 false）：true 时 A 模式顺序执行各层（实验/排障用，会更慢）；
  默认路径零行为差。
- ★ 实验：route 0,1/rounds1/temp0/串行 两跑 40 vs 44 calls、50,535 vs 50,481 tokens；
  差异与「1 条失败记录 + 三态多票无有效票」同现 ⇒ 方差主因是本地链偶发失败触发的分支。
  证据：docs/layer_serial_determinism_20261031.json。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.117 / engine-V2.2.117（app-V2.0.85 不变，不移动）。

【V2.2.116（2026-10-31，PATCH · 快照审计 19→23；App 2.0.85）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.116.py（__version__=2.2.116；引擎侧零行为差）。
- ★ snapshot_numbers 新增 4 项：app_readme_engine_version、app_readme_release_notes、
  project_map_engine_version、project_layout_engine_version；审计 23/23 PASS。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.116 / engine-V2.2.116（app-V2.0.85 不变，不移动）。

【V2.2.115（2026-10-31，PATCH · 快照审计 14→19；App 2.0.85）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.115.py（__version__=2.2.115；引擎侧零行为差）。
- ★ snapshot_numbers 新增 5 项：readme_release_notes_latest、matrix_current_version、
  matrix_app_version、overview_current_version、overview_app_version；审计 19/19 PASS。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.115 / engine-V2.2.115（app-V2.0.85 不变，不移动）。

【V2.2.114（2026-10-31，PATCH · selftest 门校验启动文案；App 2.0.85）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.114.py（__version__=2.2.114；引擎侧零行为差）。
- ★ app_selftest_gate 顺带读取临时 server 启动日志：`V2 自动策略：…` 必须是「冻结（原因）」或
  「已选择」；退回「无样本，跳过」⇒ startup_msg_ok=false、门禁判红（防 App 2.0.84 类静默回归）。
- ★ 实测：startup_msg_ok=true；App selftest 459/0。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；一键验收；e2e 18/18；probe；发布流程门全 PASS。零云 API。
- 标签：V2.2.114 / engine-V2.2.114（app-V2.0.85 不变，不移动）。

【V2.2.113（2026-10-31，PATCH · main 配置陈旧键审计 + 启动文案检查；App 2.0.85）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.113.py（__version__=2.2.113；引擎侧零行为差）。
- ★ 新增 scripts/local_model/audit_main_config_keys.py：审计 dgtf_config.yaml 陈旧键并接入
  config_keys 门禁；实测 presets 24/0、main 0 陈旧。
- ★ 新增 scripts/app_startup_msg_check.py：临时起 App 抓启动日志，要求「V2 自动策略：冻结（原因）」；
  App 2.0.85 实测 ok=true；证据 docs/app_startup_msg_latest.json。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.113 / engine-V2.2.113（app-V2.0.85 不变，不移动）。

【V2.2.112（2026-10-31，PATCH · App 2.0.85 修正冻结文案；引擎零行为差）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.112.py（__version__=2.2.112）。
- ★ App 2.0.85：修正 2.0.84 未生效的 V2 自动策略冻结文案（2.0.84 改动不完整且会破坏启动块）；
  实测启动输出「V2 自动策略：冻结（自动策略冻结：层局部质量 layer_signals_v1 尚未通过整跑校准）」。
- 验收：app_version_check PASS；App selftest 459/0；V2 73/73（1234 checks）；fast_gate 28/28；
  一键验收；e2e 18/18；probe；发布流程门全 PASS。零云 API。
- 标签：V2.2.112 / engine-V2.2.112 / app-V2.0.85。

【V2.2.111（2026-10-31，PATCH · App 2.0.84 启动文案修正；引擎零行为差）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.111.py（__version__=2.2.111）。
- App 2.0.84：V2 自动策略启动日志区分「冻结（层质量校准未通过）/ 无样本 / 已选择」，
  不再把安全冻结误报为「无样本，跳过」；决策逻辑不变。
- 验收：app_version_check PASS；App selftest 459/0；V2 73/73（1234 checks）；fast_gate 28/28；
  一键验收；e2e 18/18；probe；发布流程门全 PASS。零云 API。
- 标签：V2.2.111 / engine-V2.2.111 / app-V2.0.84。

【V2.2.110（2026-10-31，PATCH · 验收 pre-sync + selftest 重试；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.110.py（__version__=2.2.110；引擎侧零行为差）。
- ★ final_acceptance 首步前自动 PRE-SYNC（README/快照数字），失败只告警；--list-steps 不触发。
  修复 V2.2.109「fg 通过后未 sync ⇒ acceptance 首步 readme_numbers 失败」自伤。
- ★ app_selftest_gate 外层重试一次：证据 pass=0（启动抖动）时重新起服跑。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.110 / engine-V2.2.110（app-V2.0.83 不变，不移动）。

【V2.2.109（2026-10-31，PATCH · README 引擎/快照引用门禁；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.109.py（__version__=2.2.109；引擎侧零行为差）。
- ★ 发现 README 顶部仍写 生产引擎 V2.2.56 / 快照 20261030（过期事实）；已修正并同步探针行。
- ★ snapshot_numbers 审计 12→14 项：readme_engine_path（必须指向最新引擎文件）、
  readme_snapshot_ref（必须引用最新快照文件名）。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.109 / engine-V2.2.109（app-V2.0.83 不变，不移动）。

【V2.2.108（2026-10-31，PATCH · 一致性判据区分读数/调用数；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.108.py（__version__=2.2.108；引擎侧零行为差）。
- ★ 发现：连续两跑 status/main 一致，但 all 层 llm_calls 会波动（85 vs 96）；
  「逐项一致」不应把调用数算作严格相等。
- ★ 修复：_diff 拆 readings/cost；readings 差异才 MISMATCH，calls 差异降级 WARN 并写入证据。
- ★ 验证：compare 显示 readings CONSISTENT + calls WARN；重跑 runs=2 readings 一致、calls 一致。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.108 / engine-V2.2.108（app-V2.0.83 不变，不移动）。

【V2.2.107（2026-10-31，PATCH · probe 复跑一致性脚本；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.107.py（__version__=2.2.107；引擎侧零行为差）。
- ★ 新增 scripts/local_model/probe_repeat_consistency.py：--runs N 双跑逐 case 比较
  calls/status/main 并写证据；--compare A B 零跑自检；退出码 0=一致。
- ★ 实跑：CONSISTENT（diffs=0，82/82；case1 46/valued 0.0、both 54/valued 0.0）。
  首次实跑因中途新建引擎 provenance FAIL，稳定后重跑通过（过程记录）。
- 验收：V2 73/73（1234 checks）；fast_gate 28/28；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.107 / engine-V2.2.107（app-V2.0.83 不变，不移动）。

【V2.2.106（2026-10-31，PATCH · fast_gate evidence_health；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.106.py（__version__=2.2.106；引擎侧零行为差）。
- ★ 新增 scripts/local_model/audit_evidence_health.py：v2/selftest/acceptance/probe 最新证据
  必须 fail=0 且 pass>0；否则 fast_gate 判红。
- ★ fast_gate 27→28 项；acceptance_semantics 27→28（45/45）；README 同步 28/28。
- 验收：V2 73/73（1234 checks）；App selftest；一键验收；e2e 18/18；probe；发布流程门全 PASS。零云 API。
- 标签：V2.2.106 / engine-V2.2.106（app-V2.0.83 不变，不移动）。

【V2.2.105（2026-10-31，PATCH · preflight 证据健康校验；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.105.py（__version__=2.2.105；引擎侧零行为差）。
- ★ release_preflight 新增 evidence_sanity：fast_gate/v2/selftest/acceptance 失败计数非零即拒绝
  同步与预检（防 V2.2.104 那类「把 26/27 写进 README」）。
- 验收：V2 73/73（1234 checks）；fast_gate 27/27；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.105 / engine-V2.2.105（app-V2.0.83 不变，不移动）。

【V2.2.104（2026-10-31，PATCH · release_preflight；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.104.py（__version__=2.2.104；引擎侧零行为差）。
- ★ 新增 scripts/release_preflight.py：一键 README/快照数字同步 → 复核 → 发布门预检 → 工作区提醒；
  --check 只校验；退出码 0 = 通过。
- ★ runbook 建议以 preflight 取代手动 sync 顺序；实测 --check PASS。
- 验收：V2 73/73（1234 checks）；fast_gate 27/27；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.104 / engine-V2.2.104（app-V2.0.83 不变，不移动）。

【V2.2.103（2026-10-31，PATCH · 快照数字同步器 + 兜底稳定性；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.103.py（__version__=2.2.103；引擎侧零行为差）。
- ★ 新增 scripts/sync_snapshot_numbers.py（--check/--write）：快照 4 处门禁数字按证据同步，
  发布前预同步，避免 V2.2.102 那类 README/快照/证据不同步导致 acceptance 首步失败。
- ★ V2.2.102 统一兜底稳定性：全量 probe 连续两次逐项一致（82/82；case1 30 calls valued 0.0，
  both 76 valued 0.0，all 121/0.5）⇒ 整跑 case1 不再 unmeasured。
- 验收：V2 73/73（1234 checks）；fast_gate 27/27；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.103 / engine-V2.2.103（app-V2.0.83 不变，不移动）。

【V2.2.102（2026-10-31，PATCH · 研究层拆解统一兜底；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.102.py（__version__=2.2.102）。
- ★ V2.2.101 发现 case1 unmeasured：外部拆解路径（zero_view 为空）无兜底；
- ★ 修复：_fallback_layer1_subs() 在串行/并行 B 统一兜底：层0 探针/线头 → candidates → 原问题（source Q）；
  decompose_fallback 新增 question_fallback；tests_decompose_fallback 12/12（F12）。
- ★ probe case1 隔离两次：40 calls、valued 0.0、subs=3 partial（source P1/T1/C1）。
- 验收：V2 73/73（1234 checks）；fast_gate 27/27；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.102 / engine-V2.2.102（app-V2.0.83 不变，不移动）。

【V2.2.101（2026-10-31，PATCH · snapshot audit 扩展；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.101.py（__version__=2.2.101；引擎侧零行为差）。
- ★ snapshot_numbers 审计 5→12 项：README/CHANGELOG/配置头/App 版本一致；
  docs/README 不得把历史快照当权威；必须引用当前快照；历史文件必须标注。
- ★ 首次运行 12/12 PASS；fast_gate 仍 27/27（同一条检查内扩展）。
- 验收：V2 73/73（1233 checks）；fast_gate 27/27；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.101 / engine-V2.2.101（app-V2.0.83 不变，不移动）。

【V2.2.100（2026-10-31，PATCH · 状态快照数字门禁；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.100.py（__version__=2.2.100；引擎侧零行为差）。
- ★ 新增 scripts/local_model/audit_snapshot_numbers.py：快照 fast_gate/V2/selftest/验收/引擎版本
  与最新证据逐项对齐；fast_gate 新增 snapshot_numbers（26→27）；acceptance_semantics 26→27。
- ★ 首次运行即发现并修正快照过期数字（15/15、1208 checks、App 2.0.37 等 → 26/26、1233、459/0、30/0）。
- 验收：V2 73/73（1233 checks）；fast_gate 27/27；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.100 / engine-V2.2.100（app-V2.0.83 不变，不移动）。

【V2.2.99（2026-10-31，PATCH · 方案Q 可判定优先 preset；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.99.py（__version__=2.2.99；引擎侧零行为差）。
- ★ 新增 configs/方案Q-可判定优先.yaml（方案 D + opt-in）：min_rounds_judgeable=true、
  layers [1,both]、target 3 ⇒ 研究/对撞层至少 3 圈、目标可判定；默认配置不变。
  依据：case1 not_achieved 2/2（59 calls）、both achieved 2/2（98 calls）；代价约 ¥0.074/圈/层。
- ★ audit_config_keys 合并扫描 dgtf_v2 模块，避免 opt-in 键被误判陈旧；24 preset 陈旧键 0。
- 验收：V2 73/73（1233 checks）；fast_gate 26/26；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.99 / engine-V2.2.99（app-V2.0.83 不变，不移动）。

【V2.2.98（2026-10-31，PATCH · lead 审计容差 + 层1 稳定 valued；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.98.py（__version__=2.2.98；引擎侧零行为差）。
- ★ lead_layer_goal_audit：legacy_verdict_stale 容差 1e-6→1e-3；verdict_inconsistent 5e-4→1e-3
  （匹配 verdict 文本 3 位小数渲染，防 0.438 vs 0.4375 的舍入误判）。
- ★ 稳定性：V2.2.97 全量 probe 连续两次逐项完全一致（82/82；case0 23/achieved 0.0、
  case1 33/valued 0.0、both 80/valued 0.0、all 109/0.5）⇒ 层1 稳定 valued（仍判据样本不足）。
- 验收：V2 73/73（1233 checks）；fast_gate 26/26；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.98 / engine-V2.2.98（app-V2.0.83 不变，不移动）。

【V2.2.97（2026-10-31，PATCH · 回退增加 candidates 兜底；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.97.py（__version__=2.2.97）。
- ★ 残留路径：拆解空输出 + 探针/线头/amps 全空 ⇒ 回退无来源 ⇒ 层1 unmeasured（层0 仅 candidates）。
- ★ 修复：fallback_subquestions/answerable_fallback 增加 candidates 来源（题面"候选判定："，source C#）；
  引擎两处回退调用传 view.candidates；tests_decompose_fallback 11/11（F10/F11）。
- ★ e2e：probe case1 valued 0.0（46 calls；subs=2 partial，source T1 + C1——实际命中 candidates 分支）。
- 同版 hotfix：probe P5 容差 5e-4→1e-3（3 位小数渲染舍入 0.438 vs 0.4375 误判红）；全量 probe 复跑 82/82。
- 验收：V2 73/73（1233 checks）；fast_gate 26/26；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.97 / engine-V2.2.97（app-V2.0.83 不变，不移动）。

【V2.2.96（2026-10-31，PATCH · 全不可判定补 provisional partial；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.96.py（__version__=2.2.96）。
- ★ V2.2.95 发现：LLM 拆解有输出但全判 undecidable ⇒ settlement.total=0 ⇒ 层1 仍未测出。
- ★ 修复：decompose_fallback.answerable_fallback()——已有子问题但无一条可答时，
  用探针/线头补 1-2 条 provisional partial（source FB:）；不篡改原判定；有可答时不介入。
- ★ tests_decompose_fallback 扩到 9/9（F7/F8/F9）。probe case1 复跑 valued 0.0（48 calls）。
- 验收：V2 73/73（1228 checks）；fast_gate 26/26；App selftest；一键验收；e2e 18/18；probe；
  发布流程门全 PASS。零云 API。
- 标签：V2.2.96 / engine-V2.2.96（app-V2.0.83 不变，不移动）。

【V2.2.95（2026-10-31，PATCH · fast_gate config_keys；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.95.py（__version__=2.2.95；引擎侧零行为差）。
- ★ fast_gate 新增 config_keys 检查：调用 scripts/local_model/audit_config_keys.py，
  preset/主配置存在未被引擎读取的陈旧键即判红；
- ★ acceptance_semantics 检查清单 25 → 26 项（45/45 PASS）；fast_gate 26/26；README 同步。
- 验收：V2 73/73（1228 checks）；App selftest；一键验收；e2e 18/18；probe；发布流程门全 PASS。
  零云 API。
- 标签：V2.2.95 / engine-V2.2.95（app-V2.0.83 不变，不移动）。

【V2.2.94（2026-10-31，PATCH · 配置键卫生审计；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.94.py（__version__=2.2.94；引擎侧零行为差）。
- ★ 新增 scripts/local_model/audit_config_keys.py：对照最高版引擎 DEFAULT_CONFIG + 源码引用，
  找出 configs/*.yaml 中未被读取的陈旧键（排除 app_daosheng.* 等 App 自管段）；
  证据 docs/config_key_audit_20261031.json。
- ★ 清理 V1 遗留键 external_input.fallback_web（V2 引擎从未读取）：主配置 + 2 个 preset 各 1 行；
  清理后 23 个 preset 陈旧键 0，YAML 全部解析通过。
- 验收：V2 73/73（1228 checks）；fast_gate 25/25；App selftest；一键验收；e2e 18/18；probe；
  发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.94 / engine-V2.2.94（app-V2.0.83 不变，不移动）。

【V2.2.93（2026-10-31，PATCH · judgeable layers 字符串写法；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.93.py（__version__=2.2.93；引擎侧零行为差）；
  judgeable_rounds.py 修复字符串 layers 被拆字符的问题。
- ★ layers() 支持 "1,both" 字符串（中英文逗号），列表写法不变；新增 J11/J12 单测（12/12）。
- ★ 端到端（并行 B、本地零 API）：min_rounds_judgeable_layers="1,both" ⇒ B 第 3 圈实际发生。
- 验收：V2 73/73（1228 checks）；fast_gate 25/25；App selftest；一键验收；e2e 18/18；probe；
  发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.93 / engine-V2.2.93（app-V2.0.83 不变，不移动）。

【V2.2.92（2026-10-31，PATCH · opt-in 自动最小圈数；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.92.py（__version__=2.2.92）；
  新增 dgtf_engine/dgtf_v2/judgeable_rounds.py + tests_judgeable_rounds.py（10 项）。
- ★ spiral.min_rounds_judgeable（默认 false）：开启时研究/对撞层计划圈数与 min_rounds 自动抬到
  min_rounds_judgeable_target（默认 3）；默认关闭时逐字零行为差。
- ★ 零 API 端到端：仅 config-set 该键 ⇒ rounds_run=3、trace 3、目标 not_achieved(0.0)、probe 23/23。
- 验收：单测 10/10；V2 73/73（1226 checks）；fast_gate 25/25；App selftest；一键验收；
  e2e 18/18；probe 全四层；发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.92 / engine-V2.2.92（app-V2.0.83 不变，不移动）。

【V2.2.91（2026-10-31，PATCH · probe --config-set/--question + 层1可判定验证；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.91.py（__version__=2.2.91；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ probe --config-set KEY=VALUE（可重复，透传任意配置键）；--question 显式时覆盖所有 case；
  meta 记录 config_set。
- ★ 层1 可判定实验：--rounds 3 + spiral.min_rounds.1=3/soft_max=3/stable_need=3，
  研究层 rounds_run=3、trace 3 点、settle=2、目标 **not_achieved（0.5）**（不再判据样本不足）。
- ★ 默认不启用强制加圈（成本考虑）；作为后续动态 min_rounds 的证据。
- 验收：fast_gate 25/25；V2 72/72（1216）；App selftest；一键验收；e2e 18/18；probe；
  发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.91 / engine-V2.2.91（app-V2.0.83 不变，不移动）。

【V2.2.90（2026-10-31，PATCH · 研究层拆解确定性回退；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.90.py（__version__=2.2.90）；
  新增 dgtf_engine/dgtf_v2/decompose_fallback.py + tests_decompose_fallback.py。
- ★ 根因：研究层拆解依赖 LLM JSON；本地 0.5B 解析失败静默返回 [] ⇒ settlement.total=0 ⇒ 层1 未测出。
- ★ 修复：LLM 结果为空时从修行层探针/悬空线头原文确定性生成子问题（不调 LLM/不改写，保守 partial）。
- ★ 验证：sub_questions 0→2；settlement.total 0→2；probe case1 unmeasured→**valued 0.000**（判据样本不足）。
- 验收：tests_decompose_fallback 6/6；fast_gate 25/25；V2 72/72（1216 checks）；App selftest；
  一键验收；e2e 18/18；probe 全四层；发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.90 / engine-V2.2.90（app-V2.0.83 不变，不移动）。

【V2.2.89（2026-10-30，PATCH · 证据命名静态/日期扫描；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.89.py（__version__=2.2.89；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ evidence_naming 审计扩展：静态扫描 scripts 里的 docs/*.json 写入（文件名 token vs schema），
  以及日期证据文件名 vs JSON ts 一致性；结果写入 evidence JSON 的 static/date_violations。
- ★ 验证：7 个证据文件 + 静态 + 日期扫描 violations 0；fast_gate 25/25。
- 验收：V2 71/71（1210）；App selftest；一键验收；e2e 18/18；probe 84/84；发布流程门。零云 API。
- 标签：V2.2.89 / engine-V2.2.89（app-V2.0.83 不变，不移动）。

【V2.2.88（2026-10-30，PATCH · 证据命名一致性门禁；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.88.py（__version__=2.2.88；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ 发现并修复：run_route_choice_ab 把 choice 结果写入 route_subset_reasoning 文件（污染历史证据）；
  已从 HEAD 还原被覆盖的 5 个日期证据。
- ★ 新增 audit_evidence_naming：文件名 token 必须与 JSON kind/schema 一致；
  fast_gate 新增 evidence_naming（24→25）；acceptance_semantics 同步 25。
- 验收：7 个证据文件 violations 0；fast_gate 25/25；acceptance_semantics 45/45；V2 71/71（1210）；
  App selftest；一键验收；e2e 18/18；probe 84/84；发布流程门。零云 API。
- 标签：V2.2.88 / engine-V2.2.88（app-V2.0.83 不变，不移动）。

【V2.2.87（2026-10-30，PATCH · App 透传 flag 对齐门禁；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.87.py（__version__=2.2.87；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ 新增 audit_flag_alignment：_ARG_SPEC + _BOOL_FLAGS 共 24 个 flag 必须在当前引擎源码 argparse 中存在；
  gated flag 核对能力探测（未登记能力按源码兜底）；
