# SA × 引擎 × DNT 迭代设计（2026-11-28）

## 1. 引擎侧可复用设计
- 11 层契约：L1 输入 → L2 双流 → L3 形式化 → L4 执行 → L5 输出/验证。
- 层间只传结构化 evidence / contract。
- 三态：commit / pending / undecided，缺证据不编造。
- 失败可回放：每层 trace + 证据 + stop_reason。

## 2. DNT 五原语真实定位
- &：数字级 Δ 取证，0.998（0.5B）/0.872（3B），适合弱模型数字取证。
- 0：辅助，不单独当判据。
- 1：真实数据失效（0.471），不能当三态置信源。
- ing：新颖性停机，patience 2 比 3 省约 40% 采样。
- /：3B 上许可与禁止等价，默认只写许可。

## 3. SA 当前缺口
- DNT 只挂在 engine 的 meta，DNT_SA 默认关。
- autonomy 的规划/验证/重试没有 DNT 读数。
- SA 还没有把 DNT 当控制面能力调用。

## 4. 分层集成路线
### L0 可观测（本轮）
- POST /api/dnt/plan：task + evidence + history → trace/state/support/phase prompt。
- 纯函数，无副作用，不改 answer。

### L1 验证层（已落地）
- dnt_gate.evaluate：DNT 三态 + 机器证据判定。
- commit/pending 放行；undecided 仅在无 shell/file/tests 证据时硬拦。
- autonomy loop 验证后附加 dnt trace；失败理由 dnt_undecided。
- dnt trace 随 goal result 落库，供复盘/自学习检索。
- 韧性测试：shell 证据通过、空证据拦截，13/0 PASS。

### L2 规划层（已落地）
- action_governor.plan_action 计算 DNT plan 并返回 trace。
- 有 ctx.evidence 时把 DNT 三态写入 planner system：commit 可执行、pending 补证、undecided 只读取证。
- 无证据时不额外约束 planner（避免空 tool），只保留 trace。

### L3 迭代层（已落地）
- 每轮把 answer+evidence 哈希签名写入 goal.dnt_history。
- novelty_stop(patience=2)：首次信号后连续 2 轮无新证据 → 停止重试。
- 触发时 goal 标记 blocked，错误 dnt_novelty_stop，不再空转。
- 回归：重复证据停、新证据不停。

### L4 记忆层（已落地）
- MemoryStore 新增 dnt / engine 字段。
- 自主目标完成/失败时记录：DNT state/support/phase、engine backend/stop_reason/layers。
- 回归：memory stores dnt / engine PASS，总 17/0。

### L5 校准层（已落地）
- 新增 dnt_calibration：Commit Head(1) 真实数据失效 → commit 降级 pending。
- DNT gate 不再用语义支撑替代机器证据：必须 shell/file/tests/output。
- 常量：novelty patience 2，delta number tau 0.87，phase 默认 soft。
- 回归：commit head downgraded。

### L6 数字取证代理（已落地）
- dnt_number_evidence：抽取答案数字，逐数字检查是否出现在证据。
- tau=0.87（来自 DNT 交付摘要）。
- 仅作数字级代理，非通用正确率；接入 dnt_gate trace。
- 回归：supported/unsupported 两条 PASS，总 20/0。

### L7 引擎证据链入记忆（已落地）
- engine 摘要增加 layer_chain：layer/title/status/tool_events。
- 增加 evidence_types 计数。
- MemoryStore.search 索引 dnt/engine 字段，可按 sa_core / pending / layer 检索。
- 回归：layer chain、engine 检索、dnt 检索 PASS，总 23/0。

### L8 失败归因（已落地）
- dnt_layer_attribution：归一 engine layers / SA lanes，标出 error/failed 层。
- DNT gate 失败原因追加“失败层：X”；memory 记录 failed_layers。
- 回归：dnt gate attributes failed layer PASS，总 24/0。

### L9 失败反馈到重试（已落地）
- Policy.build_task 读取 goal.result.dnt.layer_attribution.failed_layers。
- 把“上轮失败层/上轮错误”注入下一次 planning context。
- 形成 执行→归因→反馈→重试 的闭环。
- 回归：policy carries failure layers / last error PASS。

### L10 失败层→重试策略（已落地）
- Policy 依据 failed_layers 的 title/tool_empty 选择策略：
  动作治理失败→换只读/不同工具；无工具事件→必须显式工具；层执行异常→单步短命令。
- 策略写入下一次 planning context 的“重试策略”。
- 回归：policy selects retry strategy PASS，总 27/0。

### L11 11 层→SA 执行器映射（已落地）
- dgtf_arch/sa_layer_map.py：11 层逐层映射 SA 组件与职责。
- coverage() 返回 mapped/total/missing；当前 11/11。
- 回归：sa layer map covers 11 layers PASS。

### L12 运行时层覆盖（已落地）
- sa_layer_runtime：按 result 实际证据标记 observed 层，缺失层写原因。
- action 目标关键层 L4/L5/L7/L9；缺 L5 等关键层 → critical_missing。
- DNT gate trace 增加 layer_runtime；memory dnt 记录 coverage_ratio / critical_missing_layers。
- 回归：accepts shell action / flags missing L5 PASS。

### L13 运行时关键层硬门（已落地）
- dnt_gate 在 critical_missing 非空时直接拒绝完成。
- L4/L5/L7/L9 缺任一层 → runtime critical missing。
- 回归：file_write 证据可过；空证据仍拦。

### L14 运行时缺口→重试策略（已落地）
- Policy 读取 dnt.critical_missing_layers。
- 写入“运行时关键层缺失：5,7 → 下轮必须产生对应机器证据”。
- 回归：policy carries runtime missing layers PASS，总 32/0。

### L15 目标租约心跳（已落地）
- 执行期间 goal-heartbeat 线程每 30s 刷新 heartbeat/updated_at。
- stale 回收窗口 60s（DGTF_GOAL_STALE_S 可调）；长任务 30s 心跳不会误回收。
- 线程/进程异常后心跳停止，180s 后目标可被 recover_stale 重排。
- heartbeat 写入使用跨进程文件锁+重读。
- 回归：stale active goal recovered / not active PASS。

### L16 optional backend 空答案兜底（已落地）
- optional_backend 拿不到云端/工具答案时，简单算术走本地安全 AST 兜底。
- 不再直接 RuntimeError: optional_backend_empty。
- 非算术问题仍返回空，由上层决定失败/补证据。
- 回归：local arithmetic PASS / local refuses chat PASS。

### L17 缺口→补证据动作（已落地）
- dnt_layer_actions 把 L4/L5/L6/L7/L9/L10 缺失映射为具体补证动作。
- Policy 重试策略追加“补证据动作：L5 工具执行证据：必须调用...”。
- 回归：policy maps missing layer actions PASS。

### L18 测试豁免收紧（已落地）
- DNT 硬门只对 goal.source=test 的合成 runner 豁免。
- 生产目标标题含 test/测试 不再绕过证据门。
- 回归：test bypass requires source=test / test source bypass works PASS。

### L19 规划前主动检索记忆（已落地）
- autonomy.runner 每次动作前 MemoryStore.search(task,3)。
- 命中 lesson 注入 ctx.memory_hits / hints。
- action_governor.plan_action 把“历史记忆（可复用）”写入 planner system。
- 回归：runner retrieves memory lessons PASS。

### L20 记忆检索改为关键词打分（已落地）
- 原 search 只做整串包含，自主任务整段查询命中 0。
- 现按英文/中文词元打分，长任务文本也能命中相关 lesson。
- 回归：memory token search on long task PASS。

### L21 待审批不算完成（已落地）
- 动作返回 approval_required / “批准 act-” 时，DNT 即使有 output 也判不通过。
- 回归：dnt rejects pending approval PASS。

### L22 多命令动作保留（已落地）
- fast_plan shell 不再静默截断分号后的命令。
- 多段命令合并为同一条 shell，执行前记 multi_command 审计。
- 破坏性关键字仍对整条命令做风险扫描。
- 回归：multi-command plan keeps steps PASS。

### L23 安装后 PATH 刷新（已落地）
- winget/pip 安装器更新注册表 PATH，当前进程 env 不会自动刷新。
- action_governor shell/write_run 执行前 _refresh_env_path()。
- 合并 HKCU/HKLM Path，去重后写回 os.environ。
- 效果：winget 装的 bat 可在当轮按名字运行。
- 回归：windows PATH refresh PASS。

### L24 layer_runtime fail-closed（已落地）
- 运行时覆盖计算异常不再返回空对象绕过关键层硬门。
- 异常时 critical_missing=[runtime]，DNT 直接拒绝。
- 回归：dnt layer runtime fail-closed PASS。

### L25 运行时层证据映射扩展（已落地）
- L0：DNT calibration 存在即观测。
- L1：DNT phase trace 存在即观测。
- L2：meta.native_control / capability_class 存在即观测。
- L8：answer + evidence rows 同时存在即观测。
- L10：dnt.layer_attribution 存在即观测。
- L3 仍不伪造，保持缺失。
- 回归：layer runtime maps L0/L1/L2/L8/L10 PASS。

### L26 运行时缺失→policy 重试映射（已落地）
- policy 同时读取 critical_missing_layers 与 layer_runtime.critical_missing。
- 下一轮任务注入“运行时关键层缺失：5,9”与具体补证据动作。
- 回归：policy reads layer_runtime critical missing PASS。

### L27 补证提示进入 planner（已落地）
- action_governor 提取任务中的“运行时关键层缺失/补证据动作/上轮失败层”。
- 写入 planner system：“上轮补证要求：...”。
- 回归：planner extracts retry hints PASS。

### L28 全权限工作区覆盖写（已落地）
- file_write 覆盖已有文件原判 destructive。
- danger-full-access 下，工作区内 file_write 降级为 write。
- file_delete/窗口关闭等仍保持审批。
- 回归：full access overwrite allowed PASS。

### L29 混合系统打法策略层（已落地）
- deterministic / engine / local / cloud 四臂统一选路。
- 规则：确定性优先、证据先行、本地优先、云为后手。
- 停止：evidence_sufficient / evidence_before_write，patience2，max_rounds3。
- action_governor 记录 hybrid_plan 审计与 result.meta.hybrid。
- 回归：test_hybrid_strategy 5 项 PASS。

### L30 混合臂运行统计（已落地）
- loop 记录 engine.hybrid_mode / first_arm / arms。
- MemoryStore.stats 增加 hybrid_runs / hybrid_done / hybrid_rate / hybrid_modes。
- 回归：hybrid mode stats PASS。

## 5. 红线
- 不改 11 层契约与 chat parity 输出。
- DNT 只读纯函数，不写外部状态、不调用 LLM。
- 缺证据必须 undecided，不能猜。