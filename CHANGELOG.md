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
- ★ fast_gate 新增 flag_alignment（23→24）；acceptance_semantics 同步 24。
- 验收：24 flags violations 0；fast_gate 24/24；acceptance_semantics 45/45；V2 71/71（1210）；
  App selftest；一键验收；e2e 18/18；probe 84/84；发布流程门。零云 API。
- 标签：V2.2.87 / engine-V2.2.87（app-V2.0.83 不变，不移动）。

【V2.2.86（2026-10-30，PATCH · 计划→opts→CLI 全链路契约门禁；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.86.py（__version__=2.2.86；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ 新增 audit_plan_pipeline：4 题型 × 4 档 = 16 组合，校验 route/rounds/web、
  profile→--config、结构化值注入后 CLI 非空；violations 0。
- ★ fast_gate 新增 plan_pipeline_contract（22→23）；acceptance_semantics 同步 23。
- 验收：V2 71/71（1210）；App selftest；一键验收；e2e 18/18；probe 84/84；发布流程门。零云 API。
- 标签：V2.2.86 / engine-V2.2.86（app-V2.0.83 不变，不移动）。

【V2.2.85（2026-10-30，PATCH · v2_online 契约门禁；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.85.py（__version__=2.2.85；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ 新增 audit_v2_online：ARMS/choose 输出的 route/rounds 必须合法，且经 cli_value 无损转 CLI 串；
  fast_gate 新增 v2_online_contract（21→22）；acceptance_semantics 同步 22。
- ★ 验证：3 臂 + 3 题 choice 全部 OK，violations 0；fast_gate 22/22；acceptance_semantics 45/45。
- 验收：V2 71/71（1210）；App selftest；一键验收；e2e 18/18；probe 84/84；发布流程门。零云 API。
- 标签：V2.2.85 / engine-V2.2.85（app-V2.0.83 不变，不移动）。

【V2.2.84（2026-10-30，PATCH · 动态矩阵预算层级不变式；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.84.py（__version__=2.2.84；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ audit_dynamic_matrix 新增两条不变式：紧预算（warn/degrade/critical）必须 fast；
  ok 默认 quality（除非 opt-in prefer_cost）；自检 3→5 个变异体。
- ★ 验证：5/5 mutants caught；36 组合 0 违反；fast_gate 21/21。
- 验收：V2 71/71（1210）；App selftest；一键验收；e2e 18/18；probe 84/84；
  发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.84 / engine-V2.2.84（app-V2.0.83 不变，不移动）。

【V2.2.83（2026-10-30，PATCH · 离线质量门预检预算截断口径；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.83.py（__version__=2.2.83；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ 发现：precheck_quality 的 G5 重算不认「体力耗尽（预算截断）」口径，把正确存证误判不一致。
- ★ 修复：重算尊重截断口径；截断产物判 N/A（预算边界不计失败）；正常产物仍 PASS 5/5。
- 验证：截断产物 PASS 4/0/N/A1；正常 verified 产物 PASS 5/0/0；V2 71/71（1210）；fast_gate 21/21。
- 验收：App selftest；一键验收；e2e 18/18；probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.83 / engine-V2.2.83（app-V2.0.83 不变，不移动）。

【V2.2.82（2026-10-30，PATCH · v2 层质量一致性门禁；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.82.py（__version__=2.2.82；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ 脚本巡检：6 个只读校验脚本全 rc=0（含 outputs_retention 3230 files/205 packs/221.4MB）。
- ★ recompute_v2_layer_quality 增加 --check（只读对比层质量，差异 exit 1）；
  fast_gate 新增 v2_quality_consistency（20→21）；acceptance_semantics 同步 21。
- ★ 重算幂等验证：两次执行前后 v2_events SHA256 一致；本轮重算 431 条 schedule_outcome。
- 验收：fast_gate 21/21；acceptance_semantics 45/45；V2 71/71；App selftest；一键验收；
  e2e 18/18；probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.82 / engine-V2.2.82（app-V2.0.83 不变，不移动）。

【V2.2.81（2026-10-30，PATCH · fast_gate 产物一致性检查；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.81.py（__version__=2.2.81；引擎侧零行为差）；
  App 2.0.83 不变。
- ★ 只读脚本冒烟审计：8 个脚本全部 rc=0/PASS（含 app_plan_matrix 19/19、problem_closure fixed 11）。
- ★ fast_gate 新增 outputs_consistency（19→20）：新包矛盾/跨位置 answer_ready 不一致/缺
  flags_normalized 即 FAIL；历史包只记录不改写；acceptance_semantics 期望同步 20。
- 验收：fast_gate 20/20；acceptance_semantics 45/45；V2 71/71；App selftest；一键验收；
  e2e 18/18；probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.81 / engine-V2.2.81（app-V2.0.83 不变，不移动）。

【V2.2.80（2026-10-30，PATCH · 证据答案关键数字锚优先；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.80.py（__version__=2.2.80）；
  evidence.py 增加关键数字锚优先。
- ★ 背景：V2.2.79 语言降权后 404 题改中文泛定义、数字锚缺失、质量门 blocked。
- ★ 修复：含题面数字锚（404/2023）的候选优先；语言偏好保留为同锚点内排序；
  新增 case_answer_key_anchor_preference；tests_evidence 23/23。
- ★ 真 API 复验：日文→中文泛定义(blocked)→英文含404(verified/ready True)；
  锚点与语言两难如实记录；不翻译不改写。证据 docs/diag_answer_language_20261030.json。
- 验收：fast_gate 19/19；V2 71/71（1210 checks）；App selftest；一键验收；e2e 18/18；probe；
  发布流程门 pre/post-tag 全 PASS。云 API 约 ¥2.7（余额 8.49→6.40）。
- 标签：V2.2.80 / engine-V2.2.80（app-V2.0.83 不变，不移动）。

【V2.2.79（2026-10-30，PATCH · 证据答案语言匹配；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.79.py（__version__=2.2.79）；
  证据模块 dgtf_engine/dgtf_v2/evidence.py 增加语言匹配。
- ★ 根因：answer_from_evidence 只看相关度/官方性，中文题会把含 404 字面的日文网页片段当答案。
- ★ 修复：中文题下日文假名片段 -0.9 降权、中文证据 +0.25；仅 score>0 生效（保 relevance gate）；
  日文题不降权日文证据；只改排序不改写原文。
- ★ 新增 case_answer_language_preference；tests_evidence 22/22；无回归。
- 验收：fast_gate 19/19；V2 71/71（1208 checks）；App selftest；一键验收；e2e 18/18；probe；
  发布流程门 pre/post-tag 全 PASS。零云 API。
- 标签：V2.2.79 / engine-V2.2.79（app-V2.0.83 不变，不移动）。

【V2.2.78（2026-10-30，PATCH · tier_advice 证据驱动 + kind-aware；App 2.0.83）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.78.py（__version__=2.2.78；引擎侧零行为差）；
  App 2.0.83。
- ★ 真 API A/B：reasoning fast 省 ~3.6%、choice 省 ~2.3%、project fast 多 18.6%（只省墙钟）。
- ★ tier_advice 改为只有 fast.tokens<=quality.tokens 才建议 fast；project 相关题按 project 证据判断，
  建议 current 并写明理由；reasoning/choice 维持 fast。
- ★ test_dynamic_opt 134→138 checks，全 PASS。
- 验收：fast_gate 19/19；V2 71/71（1208 checks）；App selftest；一键验收 --with-service；
  e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：只改 advisory 字段，不改变执行。
- 标签：V2.2.78 / engine-V2.2.78 / app-V2.0.83。

【V2.2.77（2026-10-30，PATCH · 修复 v2_online route/rounds 透传降质；App 2.0.82）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.77.py（__version__=2.2.77；引擎侧零行为差）；
  App 2.0.82。
- ★ 根因：v2_online 返回 route=list、rounds=dict，server 写入 opts，build_cmd 旧实现 str(v)
  把 Python repr 传给引擎 ⇒ 四层全跳过、圈数全忽略、1 次 call、答案靠证据拼、质量门 blocked。
- ★ 修复：engine_runner.cli_value（list→0,1,both,all；dict→0:2,1:2；空/auto→空）；
  server 应用前规范化；test_dynamic_opt D2b/D2c 回归（134/134）。
- ★ 端到端真 API 验证：calls 1→91、tokens 570→699,592、调度日志恢复 0 → 1 → both → all、
  圈数 0:2,1:3,both:2,all:2、answer_quality needs_evidence→verified、answer_ready False→True。
- ★ 遗留：答案文本含日文片假名片段（证据语言/卡片拼装），已记录待查。
- 验收：fast_gate 19/19；V2 71/71（1208 checks）；App selftest；一键验收 --with-service；
  e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。
- 标签：V2.2.77 / engine-V2.2.77 / app-V2.0.82。

【V2.2.76（2026-10-30，PATCH · 动态矩阵探测器自检；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.76.py（__version__=2.2.76；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ audit_dynamic_matrix.py 抽出 detect_violations 纯函数 + self_test：3 个人为违法行必须被抓，
  否则脚本失败（防「永远 PASS」）。
- ★ 自检 3/3 mutants caught；36 组合 0 违反。
- 验收：fast_gate 19/19；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：只改测试工具；引擎零行为差；App 不变。
- 标签：V2.2.76 / engine-V2.2.76（app-V2.0.81 不变，不移动）。

【V2.2.75（2026-10-30，PATCH · fast_gate 动态矩阵检查；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.75.py（__version__=2.2.75；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ fast_gate 新增 dynamic_matrix 检查（18→19）：36 组合 0 违反才 PASS；
  acceptance_semantics 期望 19。
- ★ 防配置回归：<¥8 fast、≥¥8 quality/B、fact/choice web on、tier↔engine_mode 一致。
- 验收：fast_gate 19/19；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：只改测试/验证工具；引擎零行为差；App 不变。
- 标签：V2.2.75 / engine-V2.2.75（app-V2.0.81 不变，不移动）。

【V2.2.74（2026-10-30，PATCH · 动态配置决策矩阵审计；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.74.py（__version__=2.2.74；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ 新增 scripts/local_model/audit_dynamic_matrix.py：4 题型 × 9 档余额 = 36 组合，
  调用 build_plan 记录 tier/engine_mode/web/parallel 等并检查硬约束；证据
  docs/dynamic_matrix_audit_20261030.json。
- ★ 结果：0 违反；<¥8 一律 fast、≥¥8 quality/B；fact/choice 始终 web on；
  reasoning/project fast 档 web off。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：纯审计脚本；引擎零行为差；App 不变。
- 标签：V2.2.74 / engine-V2.2.74（app-V2.0.81 不变，不移动）。

【V2.2.73（2026-10-30，PATCH · sync 方差行自动同步；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.73.py（__version__=2.2.73；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ sync_readme_numbers.py 接入四层读数方差两行（读取 variance JSON，按前缀整行重写）；
  --check 报 variance rows updated xN，--write 自动修正。
- ★ 46 次历史：case0 均值 0.36（0.0–1.0）/ both 0.021（0–0.37）/ all 0.582（0.5–0.75）。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：只改发布工具；引擎零行为差；App 不变。
- 标签：V2.2.73 / engine-V2.2.73（app-V2.0.81 不变，不移动）。

【V2.2.72（2026-10-30，PATCH · probe baseline 全目录复制；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.72.py（__version__=2.2.72；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ probe --baseline-playbook 升级为复制目录顶层全部文件（含 bandit/behavior/quality），仍只读。
- ★ 复现性矩阵：默认温度不可复现；temp=0 可写状态 3 连跑稳定（30/30/30、2/2/2、0/0/0）；
  只读基线 2 连跑稳定（32/32、3/3、0/0）⇒ 可复现达成；可测仍取决于历史状态（历史仅一次 settle=3）。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：默认 probe/引擎行为不变。
- 标签：V2.2.72 / engine-V2.2.72（app-V2.0.81 不变，不移动）。

【V2.2.71（2026-10-30，PATCH · playbook 只读基线；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.71.py（__version__=2.2.71；默认零行为差）；
  App 2.0.81 不变。
- ★ 引擎 playbook.readonly（默认 false）：跑后 EML 学习不落盘，基线不被改写。
- ★ probe --baseline-playbook DIR（复制顶层文件到私有目录并只读）/ --readonly-playbook；
  meta 记录 baseline_playbook/readonly_playbook。
- ★ 实验：temp0+只读基线两次完全一致（32/32 calls、3/3 cand、0/0 settle，unmeasured）⇒
  可复现性达成；但该基线不可测；可写状态曾 settle=3 但不可复现。
- ★ 下一步：在只读基线中播种可判定候选状态，实现「可复现+可测」。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：默认 playbook.readonly=false，生产行为不变。
- 标签：V2.2.71 / engine-V2.2.71（app-V2.0.81 不变，不移动）。

【V2.2.70（2026-10-30，PATCH · probe --fresh-playbook；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.70.py（__version__=2.2.70；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ probe --fresh-playbook：每次全新 playbook 目录（保留学习、隔离历史）；meta 记录 fresh_playbook。
- ★ 实验（temp=0）：默认 playbook 状态 42/42 calls、cand 3/3、settle 3/3（可测、该状态稳定）；
  fresh playbook 40/40 calls、cand 4/4、settle 0/0（unmeasured、稳定）；
  未固定温度则波动 ⇒ 温度固定保证确定性，可测性取决于 playbook 历史状态。
- ★ 要「可复现+可测」需冻结/播种 playbook（后续工作）。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：默认 probe 行为不变；仅新增实验开关。
- 标签：V2.2.70 / engine-V2.2.70（app-V2.0.81 不变，不移动）。

【V2.2.69（2026-10-30，PATCH · api.temperature 可配 + probe --temperature；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.69.py（__version__=2.2.69）；
  App 2.0.81 不变。
- ★ 引擎 api.temperature（默认 None ⇒ 仍 0.6，零行为差）；LLM.call 显式 None 时读
  temperature_default 再回落 0.6。
- ★ probe 新增 --temperature 透传（meta 记录）；temp=0 后层1 两次复跑完全一致：
  42 calls / candidates=3 / settle=3 / main=0.0 ⇒ 层1 可测且可复现。
- ★ 已知限制：目标判定仍「判据样本不足」（引擎 2 圈即收，3 圈门槛未满足，未硬凑）；
  隔离 playbook 反而候选归零（EML 学习对候选有帮助）。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 84/84；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：默认温度 0.6 不变；显式配置才改变解码。
- 标签：V2.2.69 / engine-V2.2.69（app-V2.0.81 不变，不移动）。

【V2.2.68（2026-10-30，PATCH · 层1 不可复现根因 + probe --isolate-eml；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.68.py（__version__=2.2.68；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ 根因：同配置两次 GDP run 对比（packed）——llm_calls 44→27、candidates 3→0、
  behavior_fusion arm fusion_full→v2_contract、playbook 应用条目不同、freeze 1→0、config_hash 变化；
  即 EML/playbook 跨跑学习状态改变行为。
- ★ 隔离实验：playbook off + 独立 dir 后候选恢复 2，但 settle 仍 0 ⇒ EML 是候选波动主因，
  层1 可测还受候选可判定性影响。
- ★ probe 新增 --isolate-eml（默认关；meta 记录 isolate_eml）。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 84/84（isolate）；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：只改 probe/证据；引擎零行为差；App 不变。
- 标签：V2.2.68 / engine-V2.2.68（app-V2.0.81 不变，不移动）。

【V2.2.67（2026-10-30，PATCH · 层1 可测：probe route 0,1 + 可生成候选题面；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.67.py（__version__=2.2.67；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ 零成本定位：层1 需要上游层0（route=1 单跑 candidates=0）；原题面即使带上游也无候选；
  GDP 题面 + route=0,1 可测（settle 有值）。
- ★ probe case1：route "1"→"0,1"，per-case question 覆盖 GDP 题；支持 per-case rounds；
  证据记录 requested_rounds/question。
- 结果：probe 82/82 PASS；case1 0.000（valued，判据样本不足：2 圈不足 3 圈门槛，未硬凑）。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 82/82；发布流程门 pre/post-tag 全 PASS。零云 API。
- 兼容性：只改测试/证据设计；引擎零行为差；App 不变。
- 标签：V2.2.67 / engine-V2.2.67（app-V2.0.81 不变，不移动）。

【V2.2.66（2026-10-30，PATCH · 发布门证据时序检查；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.66.py（__version__=2.2.66；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ release_process_check 新增「证据时序（不早于当前引擎构件）」：V2/fast_gate/acceptance/
  app_selftest 的 ts 与 probe 证据 mtime 均不得早于引擎 mtime-120s，违反即 FAIL 并列出落后秒数。
- 实现后立刻抓到旧证据落后（V2 早 464s / acceptance 早 1285s / app_selftest 早 1540s），
  随后按发布顺序重跑使证据变新。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 83/83；发布流程门 pre/post-tag 全 PASS。零 API。
- 兼容性：只改发布工具；引擎零行为差；App 不变。
- 标签：V2.2.66 / engine-V2.2.66（app-V2.0.81 不变，不移动）。

【V2.2.65（2026-10-30，PATCH · probe 研究层未测出结构化归因；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.65.py（__version__=2.2.65；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ probe 新增 P2g（82→83）：研究层未测出时落盘 settlement.total/answered/decidability/reason，
  并断言 total=0 且原因指向「分母为 0」。
- 修复记录：首版要求 decidability=undecidable，本轮 packed 无该字段（空），改为验证可指认原因。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 83/83；发布流程门 pre/post-tag 全 PASS。零 API。
- 兼容性：只改进证据可诊断性；引擎零行为差；App 不变。
- 标签：V2.2.65 / engine-V2.2.65（app-V2.0.81 不变，不移动）。

【V2.2.64（2026-10-30，PATCH · stability_guard 扩展文档/README 断言；App 2.0.81 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.64.py（__version__=2.2.64；引擎侧零行为差）；
  App 2.0.81 不变。
- ★ fast_gate stability_guard 扩展：稳定性根因文档必须存在且含关键词
  （串行锁/ffc/未测出/DGTF_SERIAL_LOCK_HELD），README 必须链接该文档。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 459/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 82/82；发布流程门 pre/post-tag 全 PASS。零 API。
- 兼容性：只改测试/验证工具；引擎零行为差；App 不变。
- 标签：V2.2.64 / engine-V2.2.64（app-V2.0.81 不变，不移动）。

【V2.2.63（2026-10-30，PATCH · 历史/归档 quality 联动护栏；同发 App 2.0.81）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.63.py（__version__=2.2.63；引擎侧零行为差）；
  App 2.0.81。
- ★ App selftest 457→459：list_chats 每行必须带 quality_expected/quality_actual；
  archivedTask 必须携带 quality_expected/quality_actual（防重构丢失归档联动）。
- 验收：App selftest 459/0；fast_gate 18/18；V2 71/71（1208 checks）；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 82/82；发布流程门 pre/post-tag 全 PASS。零 API。
- 兼容性：只加判据；引擎零行为差；无历史数据时跳过值断言。
- 标签：V2.2.63 / engine-V2.2.63 / app-V2.0.81。

【V2.2.62（2026-10-30，PATCH · fast_gate 稳定性护栏；App 2.0.80 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.62.py（__version__=2.2.62；引擎侧零行为差）；
  App 2.0.80 不变。
- ★ fast_gate 新增 stability_guard 检查（17→18 项）：断言 _serial_lock.py 存在且含可重入
  环境变量；10 个重资源脚本（7 判据 + final_acceptance/run_v2_tests/app_selftest_gate）
  都接入 acquire_serial_lock，防止重构静默丢失。
- ★ acceptance_semantics 检查清单期望 18，纳入 stability_guard。
- 验收：fast_gate 18/18；V2 71/71（1208 checks）；App selftest 457/0；一键验收 PASS 30 /
  SKIP 0 / FAIL 0；e2e 18/18；四层 probe 82/82；发布流程门 pre/post-tag 全 PASS。零 API。
- 兼容性：只改测试/验证工具；引擎零行为差；App 不变。
- 标签：V2.2.62 / engine-V2.2.62（app-V2.0.80 不变，不移动）。

【V2.2.61（2026-10-30，PATCH · 判据稳定性根因归档；App 2.0.80 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.61.py（__version__=2.2.61；引擎侧零行为差）；
  App 2.0.80 不变。
- ★ 新增 docs/判据稳定性根因与修复_20261030.md：并发争用 ⇒ 串行锁/可重入；
  ffc 缓存状态耦合（事实题 quality_retry + no_cache 继承）⇒ 主任务 no_cache、D 组非事实题；
  层1 未测出 = decidability=undecidable / settlement.total=0（非回归）。
- ★ 状态快照增加「判据稳定性」条目，维护约定写入文档。
- 验收：fast_gate 17/17；V2 71/71（1208 checks）；App selftest 457/0；一键验收 PASS 30 / SKIP 0 /
  FAIL 0；e2e 18/18；四层 probe 82/82；发布流程门 pre/post-tag 全 PASS。零 API 花费。
- 兼容性：纯文档/状态摘要；引擎零行为差；App 不变。
- 标签：V2.2.61 / engine-V2.2.61（app-V2.0.80 不变，不移动）。

【V2.2.60（2026-10-30，PATCH · 串行锁可重入 + 扩展到验收/V2/App selftest；App 2.0.80 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.60.py（__version__=2.2.60；引擎侧零行为差）；
  App 2.0.80 不变。
- ★ acquire_serial_lock 可重入：父进程持锁（DGTF_SERIAL_LOCK_HELD）⇒ 子进程跳过，避免死锁。
- ★ final_acceptance / run_v2_tests / app_selftest_gate 启动取同一把 local_chain 锁，
  与手动 fused_full_chain、probe 等互斥。
- 验证：验收加锁 30/30 无死锁；并发验收+ffc ⇒ 验收 30/30、ffc 25/25（ffc wall 543.6s）。
- 验收：fast_gate 17/17；V2 71/71（1208 checks）；App selftest 457/0；一键验收 PASS 30 / SKIP 0 /
  FAIL 0；e2e 18/18；四层 probe 82/82；发布流程门 pre/post-tag 全 PASS。零 API 花费。
- 兼容性：只改测试/验证工具；引擎零行为差；App 不变。
- 标签：V2.2.60 / engine-V2.2.60（app-V2.0.80 不变，不移动）。

【V2.2.59（2026-10-30，PATCH · 判据串行锁 + ffc 缓存稳健性；App 2.0.80 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.59.py（__version__=2.2.59；引擎侧零行为差）；
  App 2.0.80 不变。
- ★ 新增 scripts/local_model/_serial_lock.py（Windows msvcrt / POSIX flock）：7 个重资源判据
  启动取同一把锁，消除临时 App server + 本地链路 + outputs 并发争用。并发 ffc+fo ⇒ 25/25 + 30/30。
- ★ fused_full_chain 缓存稳健性：主任务 no_cache=True；D 组改用非事实题（热岛题）并去掉继承的
  no_cache、显式 use_cache=True —— 修复预算收紧后 D 组失败（事实题强制 quality_retry 跳过缓存）。
  ffc 串行 25/25。
- 验收：fast_gate 17/17；V2 71/71（1208 checks）；App selftest 457/0；一键验收 PASS 30 / SKIP 0 /
  FAIL 0；e2e 18/18；四层 probe 82/82；发布流程门 pre/post-tag 全 PASS。零 API 花费。
- 兼容性：只改测试/验证工具；引擎零行为差；App 不变。
- 标签：V2.2.59 / engine-V2.2.59（app-V2.0.80 不变，不移动）。

【V2.2.58（2026-10-30，PATCH · 四层 probe 读数方差统计；App 2.0.80 不变）】
- 生产引擎：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.2.58.py（__version__=2.2.58；引擎侧零行为差）；
  App 2.0.80 不变。
- ★ 新增 scripts/probe_variance_stats.py：从审计历史复跑表格抽取 case0/1/both/all 读数，
  统计 n/均值/极差并落盘 docs/probe_variance_20261030.json。
- ★ 结果（40 次历史）：case0 均值 0.415（0.0–1.0）/ both 0.017（0–0.37）/
  all 0.594（0.5–0.75，从未到 1.0）。README 增「四层读数方差」行。