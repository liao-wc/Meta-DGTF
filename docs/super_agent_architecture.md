# Super Agent · DGTF 完整架构（11 层）

> 版本：App 2.15.5（2026-11-18）· Super Agent V0.15.0 · 引擎 V2.4.1（内核已完整移植进 SA；旧输入执行链已删除）
> 定位：Super Agent 的每一次运行都走完 DGTF 的 11 层：道/哲学 → 符号方法 → 交互 → 编排 → oracle → 引擎 → 输出调度 → 发布前五段审计 → 产物发布 → 发布后验收 → 外部验证。
>
> 旧的三层调度（路由/调度/执行）快照见 [docs/reports/super_agent_architecture_3layer_2.11.md](reports/super_agent_architecture_3layer_2.11.md)。

## 一、它不是什么

- 不是给旧调度链加一个 `layers` 展示字段（2.11.363 的 `plan_by_layer` 已 revert）。
- 不是把 DGTF 生产引擎当 SA 内核：引擎只是 L5 的一个可选适配器，保持“两条线”。
- 不是另一条新链：`/api/super_agent/unified/run`（`dispatch=true`）的默认路径就是它。

## 二、架构图

```text
L0  哲学 / 道          原则、可道之道、允许未生/待证
L1  符号与方法        0 / 1 / ing / & / all；四路线；螺旋/停止
L2  交互               Web / API / CLI；accept / respond
L3  编排               ExecPlan：route / engine / budget / stop
L4  oracle              need → family；后端链 + 引擎选择
L5  引擎               dgtf_native / kernel_engine / dry（仅 3 适配器）
L6  输出调度           collect/select/synthesize/constrain/verify/render
L7  发布前审计         输入前/后、运行中、输出前、输出后
L8  产物发布           staging → audit → publish / block
L9  发布后验收         acceptance.json + replay key
L10 外部验证           确定性规则 + 人类签署（最高权）
```

## 三、11 层与代码落点

| 层 | 职责 | 代码 |
|---|---|---|
| 0 哲学 | 原则、约束、agent instructions | [philosophy.py](../dgtf_super_agent/src/dgtf_arch/philosophy.py) |
| 1 符号方法 | LANES / ROUTE_PRESETS / STOP_REASONS / SymbolicState | [symbolic.py](../dgtf_super_agent/src/dgtf_arch/symbolic.py) |
| 2 交互 | `accept(payload)` / `respond(arch)`；App 端点 URL 不变 | [interface.py](../dgtf_super_agent/src/dgtf_arch/interface.py) |
| 3 编排 | `plan(request)` → ExecPlan | [orchestrator.py](../dgtf_super_agent/src/dgtf_arch/orchestrator.py) |
| 4 oracle | `decide(request, registry)` → Decision | [oracle.py](../dgtf_super_agent/src/dgtf_arch/oracle.py) |
| 5 引擎 | EnginePort + 四个适配器 + 降级 | [engine.py](../dgtf_super_agent/src/dgtf_arch/engine.py) |
| 6 输出调度 | `schedule(engine_result, mode)`；默认 hybrid | [output.py](../dgtf_super_agent/src/dgtf_arch/output.py) |
| 7 五段审计 | pre_input / post_input / runtime / pre_output / post_output | [audit.py](../dgtf_super_agent/src/dgtf_arch/audit.py) |
| 8 发布 | stage / publish / block / prune | [publication.py](../dgtf_super_agent/src/dgtf_arch/publication.py) |
| 9 验收 | `accept(run_dir, arch)` / `replay_key` | [acceptance.py](../dgtf_super_agent/src/dgtf_arch/acceptance.py) |
| 10 外部验证 | `deterministic` / `signoff` | [external.py](../dgtf_super_agent/src/dgtf_arch/external.py) |

主流程在 [pipeline.py](../dgtf_super_agent/src/dgtf_arch/pipeline.py)；契约在 [contracts.py](../dgtf_super_agent/src/dgtf_arch/contracts.py)；App 投影在 [view.py](../dgtf_super_agent/src/dgtf_arch/view.py)。

### 3.1 dgtf_v2 内核完整移植

`dgtf_engine/dgtf_v2` 已完整移植到 [dgtf_v2_port/](../dgtf_super_agent/src/dgtf_v2_port/)：

- **133 个模块**（131 个核心模块 + formal 子包 2 个）+ 5 个数据文件；
- 当前生产引擎快照 `engine/Meta-DGTF-V2.4.1.py` 一并移植；
- 历史 `Meta-DGTF-V2.0.0 … V2.4.0` 共 211 个版本快照明确排除（版本产物，不是内核）；
- 绝对 `dgtf_v2` 导入重写为 `dgtf_super_agent.src.dgtf_v2_port`；引擎内的 project/core 路径按移植后位置改写；
- 由 [port_dgtf_v2_kernel.py](../scripts/port_dgtf_v2_kernel.py) 可重放生成，`PORT_MANIFEST.json` 记录每个模块的源/目标 sha256；
- [kernel.py](../dgtf_super_agent/src/dgtf_arch/kernel.py) 是 11 层使用的门面：oracle 路线、输出调度、五段审计、外部验证、引擎子进程；
- 门禁 [test_dgtf_kernel_port.py](../scripts/test_dgtf_kernel_port.py)：完整性 + 全量编译 + 关键导入 + 与原版逐项保真比对。

用法：

```python
from dgtf_super_agent.src.dgtf_arch import kernel
kernel.status()                    # 133 模块 / 引擎快照 / 关键导入
kernel.oracle_route("研究问题")     # 移植后的 DGTFOracle
kernel.audit_pack(pack)            # 移植后的五段审计
kernel.external_validate(pack)     # 移植后的外部验证
kernel.run_engine(task, ctx)       # 显式跑移植后的 V2.4.1 引擎（分钟级）
```

## 四、一次 run 的数据流

```text
POST /api/super_agent/unified/run
→ interface.accept
→ audit.pre_input
→ philosophy + symbolic 初始化
→ orchestrator.plan（内部 oracle.decide，复用 backend_dispatch.plan）
→ audit.post_input
→ engine.run
→ audit.runtime
→ output.schedule（hybrid：主答案不改写）
→ audit.pre_output
→ publication.stage → audit.post_output → publish / block
→ acceptance → external
→ interface.respond → App _normalize_sa_run → _sa_async_save
```

App 统一入口只保留一条路径：`/api/super_agent/unified/run` 永远走 11 层；`dispatch=false` 仅兼容别名。旧输入执行链（v2_mainchain/route_kernel/team/closed_loop 等）已在 M2 删除，不再产生 `legacy=true` 的新 run。

M3 起，L5 前接 `retrieval`（agent_loop/research/execute），L6 后接 `review`（negative 进 pre_output），L7 对 agent_loop 强制 lane 存在/route 覆盖；fail 一律阻断发布。

## 五、run.arch 契约（增量，不破坏现有字段）

```json
{
  "id": "sa-...",
  "final": "……",
  "backend": "remote",
  "stop_reason": "ok",
  "attempts": [],
  "plan": {},
  "timeline": [],
  "arch": {
    "schema": "meta_dgtf.super_agent.architecture.v1",
    "run_id": "sa-...",
    "status": "pass|warn|fail|degraded",
    "legacy": false,
    "layers": [
      {"layer": "0", "title": "哲学", "module": "dgtf_arch/philosophy.py",
       "status": "executed|skipped|error|legacy", "reason": "", "summary": "", "ms": 1}
    ],
    "decision": {"need": "", "family": "", "engine": "backend_chain",
                 "chain": [], "route": ["1", "all"], "why": [], "confidence": 0.8},
    "stages": {"pre_input": {}, "post_input": {}, "runtime": {},
               "pre_output": {}, "post_output": {}},
    "output": {"mode": "hybrid", "primary": "", "evidence_n": 0,
               "uncertainty_n": 0, "actions_n": 0},
    "audit": {"status": "pass|warn|fail", "checks": 0, "blocking": false},
    "publication": {"published": true, "dir": "...", "files": [], "blocked": false},
    "acceptance": {"status": "pass|warn|fail|blocked", "replay_key": ""},
    "external": {"status": "unverified", "authority": "deterministic_rubric",
                 "human_signoff_required": true},
    "artifacts": [],
    "degraded": false,
    "events": []
  }
}
```

`layers` 恒为 11 项（`0..10`）。没执行的层写 `status=skipped` + `reason`，不伪造执行。

## 六、五段审计与发布

| 段 | 位置 | 关键检查 |
|---|---|---|
| pre_input | oracle 前 | task 长度、route、budget、permission、session、附件/图片 |
| post_input | plan 后 | engine/chain/route/artifact_dir、预算 |
| runtime | engine 后 | engine.status、至少一个 lane、attempts、stop_reason、工具证据、预算 |
| pre_output | output 后 | 非空、非过程性文本、无占位假成功、写任务有工具证据、复核 |
| post_output | staging 后 | answer.md/run.json 可读、provenance、无密钥、大小 |

- `fail` 阻断发布；`warn` 允许发布但标 partial；`skipped` 只用于不适用检查。
- 顺序永远是 **staging → 审计 → 发布**，不是先写正式产物再补审计侧车。
- 发布失败：`<run_id>/_staging/BLOCKED.json` 保留，正式目录不出现 answer.md/run.json。

## 七、L5 引擎适配器（当前 3 个）

| 适配器 | 何时用 | lane |
|---|---|---|
| dgtf_native | 默认/动态；统一承接旧 backend_chain、agent_loop 两个 intent | native 真实四层；chat intent 为 lane 1 + 确定性 all；tools intent 为真实 0/1/both/all |
| kernel_engine | 显式 kernel / 旧 dgtf_engine 意图 | 跑 SA 内移植的 V2.4.1 引擎快照；分钟级 |
| dry | dry_run / 性能探针 | lane 1 + 确定性 all |

旧名字不再是适配器：
- backend_chain -> DGTFNativeEngine(intent=backend_chain)
- agent_loop -> DGTFNativeEngine(intent=agent_loop)
- dgtf_engine -> KernelEngine（SA 内置移植内核）

因此 engine.py 只注册 3 个适配器类；oracle/历史调用仍可用旧名字作为
route intent，但执行面统一。

四层契约：0 层产物只能进候选池；1 层是主答案来源；both 保留败方/悬置；all 只做闭合，不改写前层。适配器没跑的 lane 记录 skipped，不伪造。

## 八、Oracle 规则（纯函数，优先级从高到低）

| 条件 | route | engine |
|---|---|---|
| 显式 `ctx.engine` / `prefer_backend="engine"` / 深度研究词 | `ctx.route` 或 `0,1,both,all` | `dgtf_engine` |
| 显式 `ctx.engine="kernel_engine"` / `prefer_backend="kernel"` | `ctx.route` 或 `0,1,both,all` | `kernel_engine` |
| `dry_run` | `1,all` | `dry` |
| `images` | `1,all` | `backend_chain`（vision） |
| 显式 `backend` | `1,all` | `backend_chain`（排他） |
| 需工具 + remote key + chain[0]=remote + 权限允许 | `0,1,both,all` | `agent_loop` |
| 需工具（其余） | `1,all` | `backend_chain` |
| 默认对话 | `1,all` | `backend_chain` |

- 排序仍是 [backend_dispatch.plan()](../dgtf_super_agent/src/backend_dispatch.py)：quality 降序 → 成本升序；remote 第一，本地 `mission/local` 垫底。
- 决策日志：`dgtf_memory/super_agent_arch/decisions.jsonl`（有界 500 行）。
- 校准默认 shadow，不因一次结果改链。

## 九、产物

```text
dgtf_memory/super_agent_runs/<run_id>/
  answer.md            # 最终答案（L6 render）
  run.json             # 完整 ArchRun
  audit.json           # 五段审计汇总
  acceptance.json      # 发布后验收
  external.json        # 外部验证（默认 unverified）
  trace.ndjson         # 事件流（不含密钥）
  engine_link.json     # 可选：引擎 task_id/output_name
  _staging/            # 仅运行中；失败保留 + BLOCKED.json
```

`dgtf_memory/agent_console/async_runs/<run_id>.json` 仍是 UI 生命周期记录；两者用 `run_id` 关联。产物目录 gitignored，默认保留最近 200 个 run。

## 十、旧链删除与回滚

M2 已删除 36 个旧输入执行链模块、8 个旧测试和 `dgtf_super_agent/sim`。现状：

| 入口 | 现状 |
|---|---|
| `/api/super_agent/unified/run` | **完整 11 层**，同步/异步都走 |
| `dispatch=false` | 兼容别名，仍走 11 层 |
| `mode=team/v2/local` | 旧分支删除；team/v2/local 由 `team_engine`/`agent_loop`/本地交互壳承接 |
| `/api/agent/v2main/*`、`/api/agent/fullchain/*`、`/api/agent/closed_loop/*` | 保留 URL，内部换 `runstore`/`team_engine` |

回滚：tag `pre-old-chain-delete` 或 `git revert` M2 提交；`DGTF_SA_ARCH=0` 只作为应急短路（跳过 11 层，直接走 `backend_dispatch`，不再恢复旧链）。

## 十一、诚实边界

1. `backend_chain` 不假装跑了四层：它只有 lane 1 + 确定性 all；0/both 明确 skipped；`agent_loop` 才产生真实四层 lane。
2. `dgtf_engine` 的 lane 产物由引擎决定；SA 只写产物链接，不复制/改写引擎产物。
3. M3 的复核默认只做确定性 negative 判定、不自动改写答案；`review_repairs` 保留为显式开启入口。
4. 外部验证默认 `unverified`；规则/AI 结果不是真值，人类签署最高权。
5. 纯对话的 `final` 与后端原答案逐字一致；L6 hybrid 只在有可引用证据/显式不确定性/动作时追加补充段。
6. 内核移植是**代码级完整移植 + 关键函数保真比对**，不等于把 DGTF 引擎的所有外部依赖/历史版本都塞进 SA；历史 engine 快照明确排除，当前 V2.4.1 已包含。
7. `kernel_engine` 会真实调用引擎与 API（分钟级/计费），只在显式选择时使用；日常路径仍走 backend_chain/agent_loop。

## 十二、满血默认（App 2.15.1 / SA V0.14.0）

| 场景 | 默认路径 | 复核 |
|---|---|---|
| 纯对话 | `backend_chain` 直答 | 确定性；不调用 LLM 改写；答案逐字不变 |
| 工具/写任务 | `agent_loop`（remote 可用、非只读） | 非对话 LLM 复核 + 最多 1 次修复 |
| 深度研究 | `kernel_engine`（移植 V2.4.1） | LLM 复核 + 修复；fail 阻断发布 |
| 显式 engine/backend | 按显式值 | 同上（是否 chat 按 need 判定） |

- 关闭：`ctx.full_power=false` 或 `DGTF_SA_FULL_POWER=0`；`review_repairs` 可调。
- 无 key 时复核降级为确定性规则；`kernel_engine` 分钟级/可能计费，是满血默认的明确代价。
- 纯对话 golden 32/32 逐字仍是硬门；满血不改变纯对话答案。

## 十三、DGTF native 1:1 core（Round 1，2026-11-18）

新增 dgtf_native 运行时，直接复用原版模块而不是重写：

- 控制面：dgtf_v2_port.layer_state_machine.LayerScheduler（skip/jump/policy/frames）
- 帧栈：dgtf_v2_port.jump_stack.JumpStack（根/层/policy 帧，执行完回父帧）
- 执行面：dgtf_v2_port.contracts（LAYER_CONTRACTS + validate_result 硬闸）
- 知识面：dgtf_v2_port.memory.MemoryLake（只记 outcome/数值先验）
- 引擎：engine=dgtf_native（显式；当前 ReferenceExecutor 确定性参考执行面）

已验证：状态跳层、父子帧 trace、契约越权 blocked、预算 blocked；
Round 2 已接 LLMLayerExecutor：每层按契约生成 JSON、validate_result 硬校验、失败重试 1 次；无 key/坏契约则 blocked 并降级。
Round 3 已接 Scheduler v2（MAPE-K/EVOI/MPC/Pareto，control=scheduler）与 EML recall/episodic/consolidate；scheduler_priors 仍只含数值。
Round 4 完成真实 LLM 端到端：LayerScheduler（1→both→0→1→all，31.7s）与 Scheduler v2（0:r1→1:r1→both:r2→all:r1，37.3s）均 done/closure 完整；App 增加 native_control 透传。
Round 5 增加 arch.native 顶格输出（control/frames/trace/budget/memory）、run_brief native 摘要、App 架构卡 native 行；native vs 原版 Orchestrator 参考 closure parity 通过。
Round 6 增加生产包 parity 采样（40 包：executed/policy/current 100%，state 97.5%；jump_count 元数据单列）与 native_policy=takeover 灰度开关（默认 off；只读/研究可切 native，写任务不劫持）。
Round 7 增加 native_policy=shadow（只记录不执行）、生产答案 A/B 1 样本、compose.py 多段答案组合；takeover/off 回滚与显式 engine 优先保持不变。
Round 8 增加 native_policy 安全护栏（失败熔断/cooldown/状态文件）与 2 个 answer_ready 生产样本 A/B；native 门 14 checks，SA 261 tests。
Round 9 增加 quality.py 确定性评分协议与 max_wall_s 硬上限；native 门 15 checks、SA 263 tests；rubric 对 native 有结构偏好，不冒充客观真值。
Round 10 增加 quality rubric 校准（good 95/process 15/empty 0）与 max_cost_cny 费用硬上限；费用超限 blocked 并触发 policy 熔断；Scheduler v2 费用上限仍待接。
Round 11 将 Scheduler v2 控制循环补上 cost/wall 硬上限（执行前/后检查），native 门 16 checks、SA 266 tests。
Round 12 增加外部证据面（evidence.py + native_retrieval，可选注入层 prompt）；真实搜索 3 条、1088 字、32s、¥0.0365 闭环；native 门 17 checks、SA 267 tests。
Round 13 做模型双盲评审实验（暴露 A 位偏差）、native_retrieval=auto（仅 allow_web）与性能基线（native 31.7s/¥0.037；App chat p95 34ms/dry p95 348ms）。
Round 14 加 native 结果缓存（TTL 1800，allow_web/retrieval 不缓存；慢执行 550ms→1.67ms），native 门 17 checks、SA 268 tests；默认接管/人工标签仍待。
Round 15 给 native 缓存加 workspace 指纹（文件变化失效），evidence 检索缓存 TTL 600（第二次 0 调用）；native 门 17 checks、SA 269 tests。
Round 16 native 接管小流量经 SA 全链路：递归任务 854 字/quality 100/audit pass/published/25.1s；但诚实不确定答案会被 full_power review 判 negative，native-aware review 成为默认接管前置。
Round 17 native-aware review 落地：native quality>=70/closure/root_done 走契约复核；歧义答案 1559 字/quality 100/audit pass/published/24.4s，不再被 full_power 误杀。
Round 18 增加 native_policy=auto（默认 shadow）；auto canary 递归任务 622 字/quality 100/audit pass/published/25.7s；SA 272 tests。
Round 19-20 默认切 native_policy=auto（写/工具/显式 engine 不劫持），离线场景矩阵 8/8 PASS；SA 272 tests、fast_gate 37。
Round 21 生产 parity 可重放 39/39 state 100%（1 包视图空不可重放）；离线场景矩阵扩到 13/13 PASS（预算/无 key/显式 engine/scheduler v2）。
Round 22 默认 auto 真实样本 878 字/quality 100/audit pass/published/22.0s；TaskQueue 原子 claim（25/8=0 重复，80.7 claims/s）；native 中位 30.15s/¥0.037。
Round 23 真实运行样本 8/8 + 离线 13/13；App perf gate 校准后 6/6（dry p95 347ms）；App dry ≤300ms/native ≤28s 仍待优化。
Round 24 App dry 同步快路径：p95 348→267ms（≤300 达成），perf gate 6/6、App 自测 495/0；native ≤28s/≤¥0.033 仍待优化。
Round 25 native 输出 token 上限（2000）：中位 28.6s/¥0.032（费用目标达成，时延差 0.6s）；TaskQueue 锁线程安全修复。
Round 26 native 凭据回退到 dgtf_app.llm_credentials：无 shell env 直接链路 25.2s/690 字/quality 100；App HTTP native 仍有 blocked→backend_chain 待定位。
Round 27 修复 App HTTP native：根因全局预算不足；native 最小预算 30000 tokens/10 calls；真实 HTTP 样本 1022 字/quality 100/audit pass/published/27.2s。
Round 28 App HTTP 默认 full_power 样本成功：native 731 字/quality 100/review native_aware/audit pass/published/27.8s；真实场景 10/10、离线 13/13。
Round 29 App 3 路并发 native：墙钟 41.0s、3/3 published、quality 100（单任务 40.9s，约 1.8x 吞吐）；真实场景 12/12、离线 13/13。
Round 30 NativeGate 并发闸（默认3/120s）：3 路 App 并发墙钟39.6s、peak=3、waited/rejected=0、3/3 published/quality100。
Round 31 5 路 App 并发：墙钟36.6s、peak=3、waited=2、rejected=0、5/5 published/quality100（约3.4x吞吐）；真实样本13/13、离线13/13。
Round 32 NativeGate 自适应限流（limit 1–3，EWMA/error 驱动；默认45s/25s）：阈值过激时5路并发99.4s/5全过，默认保留3路吞吐。
Round 33 audit 失败反馈接入 NativeGate：审计 fail→limit-1；5路并发带反馈复测76.3s/5全过/quality100/limit3/audit_fail0。
Round 34 native 不再劫持只读工具任务（仅 deep 或 native_tools）；App permission 透传；真实只读工具走 agent_loop（17 tools/1164字/audit warn/published/53.1s）；真实样本14/14。
Round 35 NativeGate FIFO 公平队列 + queue_depth；5路并发真实触发 audit fail（SQL quality90），audit_fail_n=1、limit 3→2，4/5 published；真实样本15/15（含1负样本）。
Round 36 并发质量调优：默认 max_concurrent 3→2（max3 75.6s/4发布+1 audit fail；max2 95.5s/5发布/quality100），真实样本15/15。
Round 37 并发爬坡实验（max3/initial2）失败：5路110.7s、4/5发布、1 fallback+1 audit fail；回退默认 max2。
Round 38 最终验收清零：补 guard/fresh 护栏自检，FINAL ACCEPTANCE PASS 38 / SKIP 9 / FAIL 0（47 steps），README/快照同步。
Round 39 parity 最后缺口关闭：jump_count invariant 40/40，full_match 39/40；唯一不匹配为 views 空不可重放包。真实 LLM 层执行器、默认接管、Scheduler v2/EML 全量仍待后续轮次。

## 十四、验收

```bash
python -m unittest discover -s dgtf_super_agent/tests -t dgtf_super_agent
python scripts/test_sa_dispatch_policy.py
python scripts/test_sa_run_contract.py
python scripts/test_sa_architecture_contract.py
python scripts/audit_sa_contract.py
python scripts/test_sa_process_view.py
python fast_gate.py
```

App 重启后：`python scripts/test_sa_arch_e2e.py`（dry_run，零 API 成本）。


## Coordination Plane（M0/M1）

- TaskProfiler → CapabilityRegistry → Planner(DAG) → Coordinator → 现有 engine 执行面。
- orchestration=shadow 默认只记录计划，不改变执行；auto 多节点才走 coordinator。
- arch.task_profile / arch.orchestration 可审计；App 透传 orchestration 参数。
- 写出/执行硬约束：只有 agent_loop 可执行副作用；纯对话仍 backend_chain。
- M2-M6：多节点 auto（研究→综合）、native 只读 ToolBroker、App 编排摘要、20 类场景、EML 数值反馈。
- 默认仍 shadow；auto 需显式开启，写/执行仍 agent_loop。

## Full Autonomy（App 默认 / API 可显式）

- App 在 agent_console permission=danger-full-access 时默认 autonomy=full；ctx.autonomy=full / permission=full 提升 workspace-write、allow_web、allowed_tools=*。
- 动作/工具任务交 agent_loop，模型自主选择工具；纯对话仍 backend_chain。
- mission worker 透传 full 配置；full_autonomy.start_takeover / App /api/super_agent/autonomy/takeover 创建接管 mission。

## 当前 SA 运行架构（2026-11-18 · App 2.15.5 / SA V0.15.0）

总览：
App/API/CLI/Mission/Autonomy → L2 interface.accept → L0/L1/L3/L4
→ L5 EnginePort（按 ctx 动态选择）
→ L6 output + review → L7 五段审计 → L8 staging/发布/阻断
→ L9 acceptance → L10 external → arch run.json/answer.md/侧车 → App UI。

L5 当前有三条执行路径：
1. coordination：orchestration=auto/on 且 DAG 节点 >1 时，TaskProfiler →
   DAG Planner → Coordinator → run_plan；独立节点可并行。
2. sa_core：autonomy=full/takeover/unrestricted/open 或 permission=full/
   danger-full-access，且非图片/非 dry 时，走 DGTF native 运行时。
   DynamicOrchestrator 在运行时选择 answer / fast_tool / native / stop、
   layers、tools、backends：
   - answer：单次 LLM 直答 + 答案缓存
   - fast_tool：只读工具操作，不跑四层
   - native：dgtf_native.run_native，LayerScheduler + JumpStack + 四层契约 + EML
   - _run_dag：多节点计划，独立节点并行
   简单 answer/read 不再额外调用规划模型；复杂任务计划缓存 TTL 300s。
   自反馈 RL + 记忆层：每次真实 run 记录 episode 和组内相对 Q 值；
   answer 注入 memory_block，native 注入 memory_recall；动态编排可消费
   FeedbackMemory 推荐（source 标记 feedback_rl）。
   可选后端参与默认大脑：pipeline 把 registry 注入 ctx，sa_core 在无 LLM key、
   主答案失败、主答案能力不足（拒绝/空/要工具无工具证据）或 native 失败时
   调用 backend_dispatch，按质量/成本/可用性选择 DSH、WorkBuddy、网页版、
   远端或本地后端；质量升级时排除同一 remote，dry_run 不调用外部后端。
   native 内部由 OptionalBackendLayerExecutor 按状态选择：primary 无 LLM/
   本层失败/显式偏好时，用可选后端生成契约合法的 1/both/all 层结果；
   0 层仍用 ReferenceExecutor，不伪造 aspect_map。
3. engine_mod：只保留 dgtf_native / kernel_engine / dry 三个适配器。
   backend_chain / agent_loop 已并入 dgtf_native 的 chat/tools intent；
   dgtf_engine 已移除，归一到 kernel_engine。
   oracle 决定 intent；能力升级仍可切到 dgtf_native 的 tools intent。

外围自主层（驱动 SA 常驻，不属于 11 层，但负责 11 层与 App）：
AutonomyLoop: sensors → guard(11 层健康 + App + DSH 存活) → policy/backlog → goal
  → runner(SA) → verifier → memory
  加上 strategic / strategy_calibrator；
collab: human_channel / Approvals / SafetyGate / external_adapters；
常驻: App 自动线程 / detached supervisor / Windows Startup VBS(pythonw)。

App 接线：
- POST /api/super_agent/unified/run：同步/异步都走 11 层。
- /api/autonomy/status|goals|human|approvals|outbox：自主控制面。
- 产物：dgtf_memory/super_agent_runs/<run_id>/{answer.md,run.json,audit.json,
  acceptance.json,external.json,trace.ndjson}。
- 无头：SA 包导入即 CREATE_NO_WINDOW；App Popen 守卫；detached worker。

当前性能机制：简单任务规划快路径、复杂任务计划缓存、答案/native/evidence
缓存、NativeGate 自适应并发、dry-run 快路径、无头启动。


## 统一行动运行时（2026-11-19）

- LLM + 工具 + 行动 + 规则兜底统一入口。
- 精确/复合动作走 rule；模糊表达走 LLM tool calling；无候选 fallback 普通 SA。
- standalone / linked 两种执行形态。
- trace_id + action_traces/*.json 追溯。
- ActionStats 记录 source/kind 成功率与延迟，动态参与选择。
- App 控制不再散落在 server 的多处分支。