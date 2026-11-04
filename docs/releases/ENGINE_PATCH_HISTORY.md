# Engine patch history（从源码 docstring 迁出）

> 本文件保存原 Meta-DGTF-V2.2.125.py 开头的版本补丁历史。
> 源码头部只保留当前版本摘要与索引；完整历史以本文件 + CHANGELOG.md + docs/releases/ 为准。

```text
★ V2.3.1 补丁（引擎版本同步：仅 docstring 版本/发布说明索引/__version__ 3 行变化，
  推理/停止/readiness 行为与 V2.3.0 相同；App 2.3.4 自动选最高版）

★ V2.2.125 补丁（官方成本 usage 明细：记录 prompt/completion 与缓存命中/未命中 token，
  写入 packed.api_usage；仅计量，不改推理行为）

★ V2.2.124 补丁（本地自省/双判显式 json_mode=True：本地服务首 token 只允许 {、
  JSON 一闭合即停；修本地 JSON 失败回退；云请求不受影响）

★ V2.2.123 补丁（api.local_llm 优先级修复：原实现被 DEFAULT_CONFIG 的
  output.local_llm 反向覆盖，导致本地自省/双判仍用 160 tokens/0.6 置信度）

★ V2.2.122 补丁（judgeable target 按端点动态：云 8 / 本地 5；修复本地默认 8 圈导致 probe case all 900s 超时）

★ V2.2.121 补丁（终局 settlement 刷新后同步刷新 goal_now/goal_verdict；修复研究层 goal_now 与最终 view 不一致）

★ V2.2.120 补丁（层1/both 零读数判「受阻」而非平坦=达成；0.5B 本地链无外部事实时语义诚实）

★ V2.2.119 补丁（probe 本地链串行锁，避免并发负载诱发方差；引擎侧零行为差）

★ V2.2.118 补丁（probe 失败可观测：失败记录/三态无票计入证据；引擎侧零行为差）

★ V2.2.117 补丁（A 模式层间串行实验开关 spiral.layer_serial；默认 false 零行为差）

★ V2.2.116 补丁（快照审计 19→23：App README/PROJECT 结构文档版本引用；引擎侧零行为差）

★ V2.2.115 补丁（快照审计扩展：矩阵/总览/发布说明引用版本检查；引擎侧零行为差）

★ V2.2.114 补丁（selftest 门顺带校验启动文案；引擎侧零行为差）

★ V2.2.113 补丁（main 配置陈旧键审计 + 启动文案检查脚本；引擎侧零行为差）

★ V2.2.112 补丁（App 2.0.85：修正冻结文案并实测；引擎侧零行为差）

★ V2.2.111 补丁（App 2.0.84：V2 自动策略冻结文案；引擎侧零行为差）

★ V2.2.110 补丁（验收 pre-sync + selftest 重试；引擎侧零行为差）

★ V2.2.109 补丁（README 引擎/快照引用门禁；引擎侧零行为差）

★ V2.2.108 补丁（一致性脚本区分读数/调用数；引擎侧零行为差）

★ V2.2.107 补丁（probe 复跑一致性脚本；引擎侧零行为差）

★ V2.2.106 补丁（fast_gate evidence_health 28 项；引擎侧零行为差）

★ V2.2.105 补丁（preflight 证据健康校验；引擎侧零行为差）

★ V2.2.104 补丁（release_preflight 一键预同步/预检；引擎侧零行为差）

★ V2.2.103 补丁（快照数字同步器 + 研究层兜底稳定性证据；引擎侧零行为差）

★ V2.2.102 补丁（研究层统一兜底：外部拆解/全空来源）

★ V2.2.101 补丁（snapshot audit 扩展：版本/权威指针/历史标注；引擎侧零行为差）

★ V2.2.100 补丁（snapshot_numbers 入门禁；引擎侧零行为差）

★ V2.2.99 补丁（方案Q 可判定优先 preset；引擎侧零行为差）

★ V2.2.98 补丁（lead 审计容差 + 层1 稳定 valued 证据；引擎侧零行为差）

★ V2.2.97 补丁（candidates 兜底）

★ V2.2.96 补丁（全不可判定时补 provisional partial）

★ V2.2.95 补丁（fast_gate config_keys；引擎侧零行为差）

★ V2.2.94 补丁（配置键卫生审计；引擎侧零行为差）

★ V2.2.93 补丁（judgeable layers 字符串写法；引擎侧零行为差）

★ V2.2.92 补丁（opt-in 自动最小圈数 judgeable；默认零行为差）

★ V2.2.91 补丁（probe --config-set/--question 覆盖；引擎侧零行为差）

★ V2.2.90 补丁（研究层拆解确定性回退；引擎侧仅本地失败路径）

★ V2.2.89 补丁（证据命名静态/日期扫描；引擎侧零行为差）

★ V2.2.88 补丁（证据命名一致性门禁；引擎侧零行为差）

★ V2.2.87 补丁（App 透传 flag 对齐门禁；引擎侧零行为差）

★ V2.2.86 补丁（计划→opts→CLI 全链路契约门禁；引擎侧零行为差）

★ V2.2.85 补丁（v2_online 契约门禁；引擎侧零行为差）

★ V2.2.84 补丁（动态矩阵预算层级不变式；引擎侧零行为差）

★ V2.2.83 补丁（离线质量门预检 G5 预算截断口径；引擎侧零行为差）

★ V2.2.82 补丁（v2 层质量一致性门禁；引擎侧零行为差）

★ V2.2.81 补丁（fast_gate 产物一致性检查；引擎侧零行为差）

★ V2.2.80 补丁（证据答案关键数字锚优先；引擎侧行为仅答案选择）

★ V2.2.79 补丁（证据答案语言匹配；引擎侧行为仅中文题排序）

★ V2.2.78 补丁（tier_advice kind-aware；引擎侧零行为差）

★ V2.2.77 补丁（App 结构化 route/rounds 透传修复；引擎侧零行为差）

★ V2.2.76 补丁（动态矩阵探测器自检；引擎侧零行为差）

★ V2.2.75 补丁（fast_gate 动态矩阵检查；引擎侧零行为差）

★ V2.2.74 补丁（动态配置决策矩阵审计；引擎侧零行为差）

★ V2.2.73 补丁（sync 方差行自动同步；引擎侧零行为差）

★ V2.2.72 补丁（probe baseline 全目录复制；引擎侧零行为差）

★ V2.2.71 补丁（playbook.readonly 只读基线；默认零行为差）：
      配置 playbook.readonly=true 时，跑后 EML 学习只计算不落盘，基线状态不被改写，
      用于「可复现 + 可测」的有界对照（默认 false，生产行为不变）。

★ V2.2.70 补丁（probe --fresh-playbook 可复现对照；引擎侧零行为差）

★ V2.2.69 补丁（api.temperature 可配 + probe --temperature；默认零行为差）：
      新增 api.temperature（默认 None ⇒ 仍 0.6）；显式设 0.0 可做确定性对照。
      probe 增加 --temperature 透传，用于层1 可测性有界实验。

★ V2.2.68 补丁（probe --isolate-eml 可复现对照；引擎侧零行为差）

★ V2.2.67 补丁（probe 层1 可测：route 0,1 + 可生成候选题面；引擎侧零行为差）

★ V2.2.66 补丁（发布门证据时序检查；引擎侧零行为差）

★ V2.2.65 补丁（probe 研究层未测出结构化归因；引擎侧零行为差）

★ V2.2.64 补丁（stability_guard 扩展文档/README 断言；引擎侧零行为差）

★ V2.2.63 补丁（历史/归档 quality 联动护栏；引擎侧零行为差）

★ V2.2.62 补丁（fast_gate 稳定性护栏；引擎侧零行为差）

★ V2.2.61 补丁（判据稳定性根因文档 + 状态摘要；引擎侧零行为差）

★ V2.2.60 补丁（串行锁可重入 + 扩展到验收/V2/App selftest；引擎侧零行为差）

★ V2.2.59 补丁（判据串行锁 + ffc 缓存稳健性）

★ V2.2.58 补丁（四层 probe 读数方差统计；引擎侧零行为差）：
      本版为读取/证据工具：scripts/probe_variance_stats.py 从审计文档抽取历史读数，
      量化层0/both/all 的分布（非单次结论）。

★ V2.2.57 补丁（归档视图实测/预期质量；引擎侧零行为差）：
      本版为 App 发版：打开历史归档时，元信息也展示该次任务自身的实测/预期质量。

★ V2.2.56 补丁（历史卡片预期 vs 实测；引擎侧零行为差）：
      本版为 App 发版：/api/chats 每条会话附 quality_expected/quality_actual，
      前端历史卡片展示「预期 x% · 实测 y」。

★ V2.2.55 补丁（fast_gate 接入 README 数字校验；引擎侧零行为差）：
      本版为发版工具链：fast_gate 新增 readme_numbers 检查（--check），
      防 README 数字漂移在快速门禁即暴露。

★ V2.2.54 补丁（README 实测数字自动同步；引擎侧零行为差）：
      本版为发版工具链：scripts/sync_readme_numbers.py 从证据 JSON 回写 README
      实测数字（--check/--write），避免发布门数字不一致。

★ V2.2.53 补丁（预期 vs 实测：quality_actual；引擎侧零行为差）：
      本版为 App 发版：任务 GET 附加 packed 实测质量（done 时），前端展示「实测 unverified」。

★ V2.2.52 补丁（前端 rl-qf 修复 + tier_advice 提示；引擎侧零行为差）：
      本版为 App 发版：修正 rl-qf 标签模板拼接 bug，并展示 tier_advice（建议 fast）。

★ V2.2.51 补丁（opt-in 优先成本降档；引擎侧零行为差）：
      本版为 App 发版：budget.prefer_cost_when_unverified（默认关）开启后，
      verified 0 题型在预算 ok 时可按 opt-in 降 fast，fact 不降。

★ V2.2.50 补丁（tier_advice 有界 A/B 证据；引擎侧零行为差）：
      本版为 App 发版：reasoning quality vs fast 实测（fast 省 ~3.6% tokens、
      墙钟约减半、质量同为 unverified），tier_advice 附 tier_evidence。

★ V2.2.49 补丁（语义阈值标定 + 选档建议；引擎侧零行为差）：
      本版为 App 发版：0.98 阈值边界标定（3 命中/3 不命中）；verified 0 的题型
      在预算 ok 时给出 fast 选档建议（advisory）。

★ V2.2.48 补丁（前端展示 quality_forecast；引擎侧零行为差）：
      本版为 App 发版：运行读数行展示预期验证率/续航/缓存省，只读标签。

★ V2.2.47 补丁（project 质量证据扩到 0/4 + 预判结果跨进程落盘；引擎侧零行为差）：
      本版为 App 发版：project 加圈+上下文开关 A/B 补证；语义预判结果落盘 120s。

★ V2.2.46 补丁（创建前综合预期随响应下发；引擎侧零行为差）：
      本版为 App 发版：mode.quality_forecast 汇总 quality/budget/cache 三维预期，
      供 UI/调度在提交前提示。

★ V2.2.45 补丁（语义候选索引持久化 + 启动预热；引擎侧零行为差）：
      本版为 App 发版：verified 候选清单落盘 300s 复用（进程重启 0.01s 恢复），
      启动后台预热候选 embedding。

★ V2.2.44 补丁（题型 verified 期望矩阵；引擎侧零行为差）：
      本版为 App 发版：汇总 fact/reasoning/choice/project 真跑证据——加圈均未提升
      verified 率，plan.quality_expectation 输出矩阵。

★ V2.2.43 补丁（fact+web on 质量证据 + fact 高圈锚点；引擎侧零行为差）：
      本版为 App 发版：fact+web on 2/2 verified（加圈未提升质量、rounds2 更省）；
      plan.quality_retry 记录证据；fact 高圈 full 锚点 67,753。

★ V2.2.42 补丁（语义预判双层缓存；引擎侧零行为差）：
      本版为 App 发版：verified 候选清单缓存 300s + 命中结果缓存 120s，
      dynamic_opt 从 ~97s 降到 ~6.5s；语义标定扩到 3 个近重复问法。

★ V2.2.41 补丁（语义缓存命中预判；引擎侧零行为差）：
      本版为 App 发版：verified 产物 TTL 6h→168h；cache_prediction 用 BGE 近重复
      （≥0.98）预判语义命中，动态成本按 10% 计；dashboard created_at 容错。

★ V2.2.40 补丁（未验证缓存新鲜度门；引擎侧零行为差）：
      本版为 App 发版：未验证产物复用加新鲜度上限（warn 24h / critical 72h），
      plan.cache_max_age_h 透传，server 记录 cache_age_h；D5/D6 全链路验证。

★ V2.2.39 补丁（预算紧张复用未验证产物；引擎侧零行为差）：
      本版为 App 发版：plan.allow_unverified_cache（warn/critical）；
      server._find_cached_pack 同题精确匹配可复用未验证产物（语义回退仍只 verified）。

★ V2.2.38 补丁（余额续航预测；引擎侧零行为差）：
      本版为 App 发版：plan.dynamic_opt.budget_forecast（safe_runs/balance_after/advice）；
      quality 档在续航不足 reserve_runs 时自动降 fast。

★ V2.2.37 补丁（quality-retry 决策显式化 + 上下文预算分解 + 缓存 ROI；引擎侧零行为差）：
      本版为 App 发版：plan.quality_retry（fact+ok 建议 web-retry、预算紧建议 stable、
      项目/verified 不建议关闭）；budget_cap 拆 context_tokens/base_tokens；dynamic_opt.cache_roi。

★ V2.2.36 补丁（项目背景注入成本计入动态配置；引擎侧零行为差）：
      本版为 App 发版：项目题 RAG+EML 注入实测 +5,662 tokens（约 ¥0.011），
      dynamic_config 在项目题且未显式关闭时计入 context_cost。

★ V2.2.35 补丁（rounds 依赖的省层收益 + 高圈锚点；引擎侧零行为差）：
      本版为 App 发版：reasoning 高圈（rounds=2/层）实测省层收益≈0（full 62,317 反而略省
      route0 65,608），route_pruning 高圈改 keep_four_layers；高圈成本用实测锚点。

★ V2.2.34 补丁（choice 题型省层收益 + 锚点；引擎侧零行为差）：
      本版为 App 发版：choice 4 跑 A/B 显示省层约 40%（route0 50.6-50.9k vs full 85.3k），
      补全 kind-aware 收益表/短程锚点/风险证据；短程事实分支限定 kind=fact。

★ V2.2.33 补丁（短程实测成本锚点；引擎侧零行为差）：
      本版为 App 发版：fact/reasoning 短跑（总圈数<=4、B 模式）动态配置改用 A/B 实测
      token 锚点（如 fact 四层 65,427、reasoning 四层 72,799），修正可加模型 10 倍高估。

★ V2.2.32 补丁（kind-aware 省层收益；引擎侧零行为差）：
      本版为 App 发版：reasoning 题型实测省层约 39% tokens（route0 39.6-46k vs full
      70.7-74.9k），fact ≈0（61-67k 无差异）；route_pruning 改为题型实测优先。

★ V2.2.31 补丁（省层收益判定；引擎侧零行为差）：
      本版为 App 发版：6 跑多样本 A/B 显示短程事实题省层 token 收益≈0（61-67k 无显著差异）；
      plan.dynamic_opt.route_pruning 记录 advice/估算收益/证据（短程 keep_four_layers）。

★ V2.2.30 补丁（层子集质量风险标注；引擎侧零行为差）：
      本版为 App 发版：3 臂 A/B（route0 / route0,1 / full）证据表明层子集质量不单调，
      默认 union 四层更稳；显式省层保留但 plan.dynamic_opt.route_quality_risk 记录风险。

★ V2.2.29 补丁（预算层级 → 运行期墙钟硬上限；引擎侧零行为差）：
      本版为 App 发版：warn/critical 档把估算墙钟×1.5 写入 --max-minutes（显式优先），
      引擎复用 V2.2.22 起的 --max-minutes 预算机制。

★ V2.2.28 补丁（预算层级 → 运行期 token 硬上限；引擎侧零行为差）：
      本版为 App 发版：warn/critical 档把估算×1.5 写入 --max-tokens（显式优先），
      引擎复用 V2.2.22 起的 --max-tokens 预算机制。

★ V2.2.27 补丁（引擎侧 route 依赖闭包）：
      · 显式 --route 里出现 both 但缺 0/1、或 all 缺 both/0/1 时，自动补全依赖并告警；
      · 与 App 侧 route 安全门/依赖闭包同口径，防止直连 CLI 的依赖断链；
      · 未出现 both/all 的省层 route 不受影响（保持省层语义）。

★ V2.2.26 补丁（route 子集感知动态成本模型；引擎侧零行为差）：
      本版为 App 发版：dynamic_config 的成本估算改为 层子集 × 圈数 的可加模型，
      用 3 臂有界云实测校准（docs/dynamic_cost_calibration_20261029.json）。

★ V2.2.25 补丁（动态配置细化：多圈档候选 + 缓存命中感知；引擎侧零行为差）：
      本版为 App 发版：fast 档枚举 fast/economy/critical 圈数，按成本约束与质量估算
      多目标选择；精确缓存命中按 10% 成本计入可行域；plan.dynamic_opt 增加 route/cache 读数。

★ V2.2.24 补丁（动态配置优化 + 动态依赖调整；引擎侧零行为差）：
      本版为 App 发版：道生 plan 新增 route 依赖闭包（both 补 0/1，all 补 both/0/1）与
      预算×质量×成本多目标动态配置（plan.dynamic_opt）；引擎参数通道复用 V2.2.23。

★ V2.2.23 补丁（route 安全门；引擎侧零行为差）：
      本版为 App 修复发版：道生 route 预测默认改为 union（预测只增不减，默认仍四层），
      可用 route_policy: preset|union|predict 显式选择；引擎参数通道复用 V2.2.22。

★ V2.2.22 补丁（动态最优配置全流程可达）：
      · 新增 --max-minutes / --max-tokens：把 run() 早已支持的墙钟/令牌预算
        从 CLI/App 真正接通（此前 main 从不传 ⇒ 运行期墙钟降档路径不可达）；
      · 预算到达时 dynamic_adjust 在层/波边界自动降档 fast（质量下限允许时），
        与显式圈数锁定语义一致（rounds_locked 场景不改圈）；
      · 默认不给 => 0 => 与 V2.2.21 行为逐字相同。

★ V2.2.21 补丁（道生模式与标准模式融合 · 引擎侧零行为差）：
      本版为 App 融合发版：App 侧 auto/standard 统一解析为 daosheng 模式
      （道生模式成为标准模式），引擎参数通道（--mode/--parallel/--thinking/
      --rounds/--config）完全复用 V2.2.20 已验收的机制，源码除版本号/本说明外
      与 V2.2.20 逐字相同。全链路由 App 2.0.46 的 fused_full_chain 判据验证。

★ V2.2.20 补丁（道生支路接入统一模式体系，方案 A）：
      · 道生 plan 现在把 engine_mode 一并作为 --mode 透传，并带 unified_config
        （MODE_CONFIGS 的专门配置）与 rounds_locked 标记；
      · 引擎 --mode 规划时：若本次显式给了 rounds（道生质量档/快档），
        标记 rounds_locked ⇒ 运行期 dynamic_adjust 只调 thinking/web，不改圈数
        （与「显式圈数优先」补丁口径一致）；
      · _auto_mode_tick 只在 patch 带 cap_rounds / rounds_extra 时才改圈
        ⇒ 锁定场景不会静默改用户的圈数计划，调整仍落 packed.auto_mode。
      · 默认（不给 --mode）逐字保持 V2.2.19 行为；只改道生支路与动态调整守卫。

★ V2.2.19 补丁（输入驱动自动模式 + 每模式专属配置 + 运行期动态调整 + 模式集裁剪）：
      · 模式集只保留 B / serial / fast（web 降为标志位；A、C-H 从用户面移除）；
      · 新增 --mode auto|B|serial|fast：由题面（事实/推理/选择/长度）+ 显式预算
        自动选最优模式（枚举 oracle 可证 regret=0；不可行显式 fallback，不假装最优）；
      · MODE_CONFIGS 为每个模式给出专门配置（parallel/thinking/effort/web/rounds），
        App 与引擎共用同一事实源；
      · 运行期 dynamic_adjust：预算超支降档 fast、fast 质量代理低于目标升档 B，
        调整落 packed.auto_mode（含 reason/alternatives/optimality，可审计）；
      · --parallel 用户面只留 serial/B/auto；旧 mode A-H 显式回落 B 并留痕。
      · 默认（不给 --mode）逐字保持 V2.2.18 行为（零行为差，便于回归对照）。

★ V2.2.18 补丁（项目流程门；引擎侧零行为差）：
     把「发版流程」本身变成可复跑的门：scripts/release_process_check.py 校验
     引擎/App/配置/文档/标签/证据新鲜度/README 数字一致性；fast_gate、
     run_v2_tests、final_acceptance、app_selftest_gate 各自写 latest 证据 JSON
     （docs/*_latest.json，release_process_check 逐项核对）。
     引擎源码除 __version__/docstring 外与 V2.2.17 逐字相同（可 diff 复核）。

★ V2.2.17 补丁（本地 prompt 瘦身：行去重 + 噪声块截断 + 尾部保护）：
     真实 584 条引擎 prompt 统计：行级完全去重可省 **45.3% token**（106.6 万→
     58.3 万），且 schema/指令行零丢失 —— prompt 里「参考记忆特征」被重复
     2~3 次、「Agent知识回声」/「0层侧面清单」重复多份，0.5B 既读不完也读不
     准（p50 2042 token，50% 被 2048 右截断）。
     本版在 LLM.call 里对【本地端点】做纯函数瘦身：行级完全去重 + 已知噪声块
     只留第一份并截到 CAP + 尾部 TAIL 字符原样保护；云端点一字不动（零行为
     差），可用 --local-prompt-diet off 关。packed 新增 llm_prompt_diet 读数。
     判据：tests_local_prompt_diet.py（纯函数 + 门控 + 变异体）。

★ V2.2.16 补丁（JSON 期望显式声明：本地约束解码通道）：
     json_mode=True 的调用（dual_judge / he_amps / probe_* / phase_probe /
     self_check / decompose_* / assess_* 等 12+ 处）此前只把 JSON 期望写成
     response_format（OpenAI 语义）与一句 system 提示；本地 shim 不看它，
     服务端也没有解码级约束 ⇒ 0.5B 在长 prompt 下 **0% 以 { 开头**、全部
     撞 max_new（224）：解析不出结构、每跑几十次 json_repair、墙钟被拖长。
     本版在 LLM.call 把 json_mode 经 extra_body 显式摊到请求顶层（与 stage
     同一条已打通的通道）：shim 透传给服务，服务端做「首 token 只允许 {
     开头 + JSON 一闭合即停」。云端忽略未知字段 ⇒ 云档零行为差。
     判据：tests_json_force.py（纯函数 + 接线 + 变异体）、test_graph_decode
     G11/G12（显式 JSON 通道/首 token 约束）。
     另：本地端点（base_url 指本机）时，output.self_check_mode /
     output.dual_judge_mode 的**默认档 llm** 自动切 local —— 原来 llm 档
     经 shim 把自然语言 prompt 发给 LoRA 适配器，契约不符（适配器要结构化
     payload），实测 dual_judge 74/74 条输出都不是 JSON。显式 CLI / 配置
     非 llm 值一律尊重（只动「还是默认 llm」的两项）。

★ V2.2.15 补丁（stage 登记闭环 + 本地链路结构优化）：
     (1) 审计 K4 闭环：expand_pair / expand_pair_merged /
         expand_pair_merged_fixup / ing / he_amps / manifest 六个 stage 在
         DEFAULT_CONFIG.api.thinking.stages 里补登记（值 = thinking.default
         = "disabled" ⇒ 与「未声明时掉回 default」逐字等价，零行为差）。
         此前审计口径「代码里传的字面 stage 都必须在配置里声明」自 V2.2.4
         起一直是红的（8 个调用点、6 个名字），根因是这些调用只借 stage
         做成本归因/思考档位，从未在配置里登记。
     (2) 本地链路（服务侧，见 dgtf_local_llm/service.py）：底座 fp32
         （1660Ti/TU116 无 tensor core，fp16 Linear 命中 cutlass wmma
         仿真核 0.5ms/次）⇒ 单 token graph replay 59→28ms；CUDA graph
         支持 temp>0 采样与重复惩罚（此前只有 temp==0 能走 graph，而引擎
         绝大多数调用 temp 0.2~0.9 ⇒ 全落慢路径）；base stage 显式禁用
         适配器（此前沿用上一次 set_adapter ⇒ 底座输出被别的 LoRA 污染，
         实测 re_anchor 多吐 "anchorText" 幻觉键）；graph 按「LoRA stage
         各一张 + base 共用一张」复用（graph 数 ~18→5，显存 −70%）。

★ V2.2.14 补丁（re_anchor few-shot）：本地 0.5B 底座在锚点重述
     prompt 下 (a) 不出 JSON（纯文本复述即 EOS）⇒ touched/untouched
     恒空 ⇒ aspect_units 永不登记 ⇒ 修行层目标读数「零存量」；
     (b) few-shot 后 schema 通了但确定性复读撞上限 ⇒ JSON 截断
     （复读由本地适配层 repetition_penalty 治理，见 gates.
     BASE_STAGE_REP_PEN）。★ 模板行与示例不能共存——实测共存时
     弱模型照抄模板占位符「≤80字一句话」⇒ 模板行去掉，只留示例。

★ V2.2.13 补丁（LLM 调用显式携带 stage）：shim 此前按文本关键词猜 stage、
     兜底 self_check ⇒ 本地跑里全部主生成 stage 都被路由到**自省 LoRA** +
     64 token（题不对文：JSON 截断、amps 抽不出、修行层读数「存量为 0」）。
     现在 `LLM.call()` 把 `cost_stage or stage` 写进请求 extra_body.stage：
     本地 shim 读它选对适配器（无 LoRA 的 stage 用 base model），云端忽略
     未知字段零影响。引擎记账的 stage 与服务执行的 stage 终于同源。
★ V2.2.12 补丁（四层目标读数的「结构性读不出」）：实测 213 包里修行层
     goal_verdict 211 个空白 —— `_lg_aspect_margin` 要求 ≥3 个逐圈点，而默认
     soft_max=2 圈只给 2 点 ⇒ 读数永远 None。现在恰 2 点用 (V2−V1)/V1 的
     2pt 口径（带 `excavate_basis` 标注，不与 halves 混口径）；verdict 恒非空
     （算不出给**可指认**的未测出原因，不再是空串）；`goal_now` 读数明细
     落盘出口；元层加 `crystallize_detail`（195/198 个 crystallize=1.000 的
     天花板效应下，保留语义、另给每件事的量）。
★ V2.2.11 补丁（就绪原因的出口补齐 + 兜底）：`answer_ready_reason` 此前只写进
     decision_trace，而 answer_ready 有 3 个出口 ⇒ 读 quality 的消费者（一致性
     护栏 / App 产物索引 / bench）永远看不到「为什么没就绪」。实测 85 个未就绪
     包里 73 个属于这种情况。现在三出口同源；且未就绪而原因仍空时，由过程合同 /
     原始就绪 / 答案质量 / 题型 拼出**可指认**的原因，不留空。
★ V2.2.10 补丁（补上成本归因的第三批盲区）：7 处调用点补 stage。
     V2.2.9 只修了「传了变量但值是 None」；打点抓栈又抓到 7 处**根本没传**
     （引擎 3 处 `_call_long` + 模块 4 处 `llm.call`）。根因是**判据范围不够**：
     原 AST 审计只扫主文件、只扫 `*.call(` ⇒ 报「0 处缺失」而产物仍有盲区。
★ V2.2.9 补丁（补上成本归因的第二个盲区）：新增独立 cost_stage 参数。
   `stage` 一个参数承担三种语义（thinking 档位 / 联网授权 / 成本标签），
   而它未声明时为 None ⇒ 实测一跑里 2/13 次调用、4224/21323 tokens
   落进 `unknown` 桶（AST 判据查不出：它只看有没有这个 kwarg）。
★ V2.2.8 补丁（产物落盘不再被单层渲染拖死）：逐层明细渲染失败只降级该层
   （实测：0 层由 zero_generation 产出的是**另一套结构**、没有 anchor，
     渲染器假设四层同构 ⇒ KeyError ⇒ 整份产物丢失）。
★ V2.2.7 补丁（新增读数，默认不改判定）：答案门 answer_gates。
  就绪门拦得住「空」，拦不住「偏」—— 实测三个反例都 answer_ready=True：
  心率题答了定义（coverage 1.00）、HTTP 503 答成 Retry-After 头（0.90）、
  HTTP 301 答「指定网址的方式」（0.50）。coverage 是子问题作答率，不是正确性。
  新增 `dgtf_v2/answer_gates.py`（纯函数，可离线复算）：按题型分叉校验
  「答案是否针对本题」，并把跨视角一致性 α 作为**警示而非阻断**（α 低是三层
  真实分歧，不等于答案错；实测拿它阻断会误杀 108 个正确答案）。
  `output.answer_gates = {enabled, block}`：enabled 默认 true（只写
  quality.answer_gates 留痕），block 默认 false（不动 answer_ready）。
  ⇒ 默认跑次逐字行为不变，只多一个读数键。

★ V2.2.6 补丁（opt-in，默认关 ⇒ 不打开时逐字行为不变）：失败熔断。
  端点持续不可用时，原实现按 max_retries 逐次重试并**吃满每次超时**
  （实测：本地档三次 503 各 111s ⇒ 一次失败白耗 ~333s；云 API 熔断/限流同样踩）。
  配置 api.circuit_breaker = {enabled, fail_threshold, cooldown_sec}：
  连续 fail_threshold 次尝试失败 ⇒ 冷却期内**不再发起 HTTP**，直接快速失败；
  冷却结束放行一次试探，成功即复位。省下的墙钟与跳过的调用数进产物
  （llm_cb_opened / llm_cb_skipped），不是只写在日志里。

★ V2.2.5 补丁（零行为差，只补归因）：对撞层展开与 & 生成共 4 个调用点
  原先不带 stage，在 llm_by_stage 里全部落进 unknown（实测一跑占 55% tokens、
  243s 墙钟却无法归因）。现补具名 stage（expand_pair / expand_pair_merged /
  expand_pair_merged_fixup / he_amps），调用参数、次数、输出一个字不动；
  仅使成本可归因。所有产出的读取方按「未知键降级为键名」兼容，无需同步改。

★ V2.2.4 补丁（默认零行为差，全部 opt-in）：本地档对接 CUDA graph（贪心解码/批量合批/
  judge_timeout 90s）；服务端 /generate_batch；默认 llm/auto 行为不变。

★ V2.2.3 机制层（默认零行为差，全部显式 opt-in）：
  · output.self_check_mode = "llm"(默认) / "auto_narr" / "auto" / "local" / "off"
      auto_narr = 决策字段仍走 LLM（收窄 prompt：只答可疑候选/&/复述/逃逸），
                  unsaid 计数/复述率/叙述与渲染由确定性核 fine_check 本地化；
      auto      = 仅当**运行时 provenance** 判定「无可疑候选、无复述、无静默」
                  才跳过 LLM（跳过时决策字段由确定性核给出）；
      local     = 本地模型出语义字段，确定性核做计数/复述校验，不一致升级云；
  · output.thinking_stage_overrides = {}  # 环节级 thinking 优先级覆盖
  · output.dual_judge_mode = "llm"(默认) / "cache" / "auto"（判定缓存/结构先验）
  · 确定性自省核 `dgtf_v2/fine_check.py`（纯函数，供离线回放与独立复核）。
  默认配置下以上均不改变任何调用/输出 ⇒ 与 V2.2.2 逐字行为一致。

★ 变更记录（各版 changelog 与收束摘要）**不在代码里** —— 见仓库根目录 `CHANGELOG.md`。
  代码正文只解释「这段**当前**为什么长这样」，不留版次批注。
```
