# Meta-DGTF 纯本地混合生态链路 · 混合系统模式部署（2026-11-28）

> **2026-11-28 04:30 严格打法迁移**：0.5B 已停，快速通道改 Qwen3-4B + Ollama（CPU pinned），
> 主推理改 35B CUDA MoE offload；wackMall-hybrid 本地构建中。详见
> `docs/playbook_migration_20261128.md`。下文 §1–§4 的 0.5B/纯 CPU 描述为迁移前历史记录。

来源：DeepSeek 分享 `on7nux9xjc8najycqs`（语言语义层 + 外挂打法）、
WorkBuddy 分享页 `w5StoaAcoy7L4Ga9UrMbAv`（本机生态工具面）。
承接：`docs/hybrid_chain_20261127.md`、`docs/打法对齐_语言语义层与外挂_20261128.md`。

---

## 0. 一句话结论

**混合系统模式已在本机真实部署并接通**：App 以 `hybrid / auto / balanced / global_overlay`
运行；简单任务走 0.5B 快通道（Forge → shim → 8772），复杂任务走 Qwen3.6-35B-A3B
（llama.cpp，CPU + MoE），检索走 LodeDB CUDA sidecar，编排走 microAgents，守护由
`hybrid_chain_watchdog` 常驻。10/10 部署清单为真，判据 43/0 + SA 5/5 + 混合链 S1–S11 全 PASS。

> 证据快照：`docs/reports/hybrid_deploy_latest.json`（2026-11-28T03:19:30）

---

## 1. 部署形态

```
App / 引擎（hybrid, auto=1, policy=balanced, global_overlay=1）
  │
  ├─ 简单任务 ──→ 8081 Forge 护栏代理 ──→ 8773 openai_shim ──→ 8772 Qwen2.5-0.5B + 4 LoRA
  │                                                                 (self_check / min / dual_judge / route)
  └─ 复杂任务 ──→ 8080 llama-server（CPU, Qwen3.6-35B-A3B UD-Q4_K_M, 40 层全 MoE offload）
                                                                    thinking budget = 0

检索：LodeDB 8774（CUDA MiniLM）← App 通过 sidecar 桥接 / SA L5 直接使用
编排：microAgents 1.3.6（App Python313）+ micro_agents_bridge（8 个 SA 工具）
守护：scripts/hybrid_chain_watchdog.py --interval 20（WMI pythonw 常驻）
      + dgtf_app/hybrid_chain_supervisor.py（App 启动/每 60s ensure，hybrid 才动作）
控制面：dgtf_memory/hybrid_chain_mode.json（hybrid / auto / balanced / global_overlay）
```

**默认 legacy 没动**：模式文件只被 App 进程读取（`_app_process()`），测试/脚本仍 legacy；
显式环境变量优先于部署文件。回退：`python scripts/hybrid_deploy.py --deactivate`。

### 1.1 与分享最终部署清单的对齐

| 分享清单 | 本机落地 | 状态 / 差异原因 |
|---|---|---|
| llama-wackMall-hybrid（1660Ti 6GB preset） | 官方 llama.cpp b12811 **CPU 版** + 40 层 MoE offload | 功能等价；GPU 仅 ~82MB free，CUDA 版会 OOM；未编译 fork（无 nvcc/VS 链接链） |
| Qwen3.6-35B-A3B UD-Q4_K_M | 同模型 22.13GB，`qwen35moe` 架构识别正常 | ✅ |
| Qwen3-4B + Ollama 快通道 | Qwen2.5-0.5B + 4 LoRA（8772）+ shim（8773）+ Forge（8081） | 适配本机显存：4B 放不进已被 8772/rag/LodeDB 占满的 6GB |
| LodeDB（15MB，cuda） | LodeDB 2.3.2 + 8774 sidecar；`effective_device=cuda`，CPU 直接 503 | ✅ |
| microAgents（<1MB） | microAgents 1.3.6 + `micro_agents_bridge`（8 工具/schema 7） | ✅ |
| Forge Proxy / Mellea | Forge 0.10.2 proxy 8081（二选一，选 Forge） | ✅ |
| 有界验证-修复闭环 | DNT 五原语 + 引擎质量门 + 四行冒烟；DNT 默认仅 meta | 部分：DNT 默认关（设计），不阻塞链路 |
| 四行 smoke 全 PASS | `scripts/hybrid_smoke_test.py` PASS 4/4 | ✅ |
| 32GB RAM + 6GB GPU | 32GB / 6144MiB；长稳采样 min free ≈69–82MB | ✅ 但显存极紧，见边界 |

---

## 2. 本轮实改（都是真问题）

| # | 问题 | 修复 |
|---|---|---|
| 1 | CUDA 版 llama-server 在只剩 **376–405MB** 空闲显存时会 OOM/假死 | `start_llama_server.py` 新增 `--build auto|cpu|cuda`：读 `nvidia-smi` 空闲显存，<3500MB 自动选 CPU 版；实测选 `tools/llama-cpu` |
| 2 | 35B 在 CPU 上先把 token 花在 thinking，1+1 也要 16s 且 `content` 为空 | 启动参数默认 `--reasoning-budget 0`（可用 `DGTF_LLAMA_REASONING_BUDGET` 覆盖）；1+1 实测 **6.7s 返回 "2"** |
| 3 | 一次性 watchdog 拉起的 8081/8774 会随父进程退出而消失 | 新增 `scripts/hybrid_chain_up.cmd`，用 **WMI Win32_Process.Create** 启动常驻 watchdog（父进程 WmiPrvSE，脱离 DSH/终端 job）；8080/8081/8774 已持续在线 |
| 4 | App 进程（Python313）没有 microAgents，编排层显示 unavailable | 在 Python313 装 `microAgents 1.3.6`（仅依赖 requests/urllib3）；`orchestration.available=true` |
| 5 | 发版门禁/终端退出时的 Ctrl+C 会连带打断 console 版 sidecar（`^C` 后 8081/8774 同时掉线） | watchdog 与 Forge/LodeDB sidecar 改用 **pythonw.exe**（无控制台，日志走文件）；WMI 重启后 10/10 清单恢复 |
| 6 | 外部 watchdog 被清理/机器重启后不会自愈 | App 内建 `hybrid_chain_supervisor`：启动即 ensure + 每 60s 复查，心跳 >90s 才用 pythonw 拉起；legacy 零副作用 |
| 7 | 「服务在」不等于「链路通」 | 新增 `scripts/hybrid_smoke_test.py` 四行冒烟：35B / Forge→0.5B / LodeDB cuda / microAgents+SA+DNT；**PASS 4/4** |
| 8 | 稳定性没有证据，只有一次快照 | 新增 `scripts/hybrid_stability_monitor.py`：无头 30s 采样，连续≥2 点不可用才计事故，写 JSONL + 汇总 |

其余为既有能力的**真实接线复验**：LodeDB CUDA 检索、Forge 透传、DNT 三态、
任务级复杂度路由、11 层契约、SA chat parity。

---

## 3. 实测证据

### 3.1 部署清单（App `/api/self/hybrid_ecosystem`）

| 项 | 结果 |
|---|---|
| svc_8772 | ✅ status=ready |
| shim_8773 | ✅ models=['local'] |
| forge_8081 | ✅ models=['local'] |
| llama_8080 | ✅ Qwen3.6-35B-A3B-UD-Q4_K_M.gguf |
| lodedb_cuda | ✅ effective_device=cuda |
| retrieval_sidecar_8774 | ✅ /health ok, gpu_ok=true |
| sa_contract_11 | ✅ 11 层 |
| engine_hybrid_wiring | ✅ engine_runner.engine_overrides |
| skills_sa_gate | ✅ workbuddy_tools |
| status_api | ✅ /api/self/hybrid_ecosystem |

兼容矩阵：`legacy_ready=true / hybrid_ready=true / sa_ready=true / blocking=[]`。

### 3.2 判据

| 判据 | 结果 |
|---|---|
| `dgtf_app/test_local_chain.py` | **PASS 43 / FAIL 0**（8 个变异体全被抓到） |
| `test_sa_architecture_contract` | PASS |
| `test_sa_chat_parity` | PASS（32 cases，逐字） |
| `test_sa_run_contract / dispatch_policy / engine_takeover` | PASS / PASS / PASS（10 checks） |
| `scripts/test_hybrid_chain.py` | **S1–S11 全 PASS**（含真打 llama，content='2'） |
| `scripts/test_hybrid_ecosystem.py` | PASS（兼容矩阵/动态调优/技能/变异体） |
| `scripts/test_hybrid_deploy_mode.py` | PASS（部署控制面 + 任务级路由） |
| `scripts/test_hybrid_chain_watchdog.py` | PASS（健康/拉起/grace/加载中/目标） |
| `test_workbuddy_skills / token_router / adapter_pool / audit_recorder / error_correction_capture / lodedb_bridge` | 6/6 PASS |
| `scripts/test_hybrid_chain_supervisor.py` | PASS（legacy/hybrid/拉起/失败/冷却/线程） |
| `scripts/hybrid_smoke_test.py` | **PASS 4/4**（35B content='2' / Forge choices=1 / LodeDB cuda+原文 / microAgents+11 层+DNT） |
| `scripts/hybrid_stability_monitor.py --once` | PASS（5/5 必需服务 + 10/10 清单 + watchdog 心跳） |
| `scripts/test_hybrid_select_failover.py` | PASS（S1–S8：健康选 llama / llama 掉线回退 forge / 全掉线不假成功 / latency→shim / 任务级 / 预算过滤 / 显式优先 / legacy 隔离） |
| `scripts/hybrid_delivery_check.py --min-samples 5` | 演练 **DELIVERY PASS**（D1–D10）；04:48 后按 `--min-samples 60` 跑最终版 |

### 3.3 任务级动态路由（真实 App 任务，不是纯函数）

| 任务 | 复杂度 | 生成的 `runs/<id>.yaml` | 结果 |
|---|---|---|---|
| 「只回复两个字：收到」 | 低 | `api.base_url: http://127.0.0.1:8081/v1`，`model: local` | **完成 exit 0**，产物 `20261128_032300_只回复两个字收到.md`（6463B），墙钟 807s；shim stage 计数 28 → 218（Forge 未丢 stage）。慢在引擎质量流水线，不在链路 |
| 「请分析并比较…多步实现路径…」 | ≥0.45 | `api.base_url: http://127.0.0.1:8080/v1`，`model: qwen3.6-35b-a3b` | 走 35B；验证后取消（`/cancel`，exit 1） |

### 3.4 直连冒烟

| 通道 | 读数 |
|---|---|
| 8080 llama（无 thinking） | **6678 ms → "2"**，prompt 21 / completion 4 |
| 8081 Forge → 8773 → 8772 | 5846 ms → "3"（0.5B；简单快通道不保证算术，算术语义走 35B） |
| 8080 /v1/models | `qwen3.6-35b-a3b`，n_params=34,660,610,688，Q4_K_M |
| 8773 /health | `explicit_stage=218, mismatch_avoided=205`（显式 stage 通道真实生效） |
| 8774 /health | `effective_device=cuda, gpu_ok=true, allow_cpu=false` |

### 3.5 动态选择读数

`selection = {upstream: llama, base_url: http://127.0.0.1:8080/v1, reason: auto:balanced}`
候选时延：llama 3.0ms / forge 10.7ms / shim 7.0ms（/v1/models 探活）。
选择仅看模型列表健康 + 时延 + 任务复杂度；llama 掉线时自动回退 shim，不假成功。

### 3.6 App 内建自愈实测（主动杀掉外部 watchdog）

| 步骤 | 读数 |
|---|---|
| 杀掉前 | watchdog PID 4784/17936，state 心跳正常 |
| 主动 Stop-Process | 03:40:39 后 state 停更（故意制造的故障） |
| App 线程判定 | state_age=133.7s > 90s 阈值 |
| 自动拉起 | 03:42:53 App 线程 spawn 新 watchdog **PID 5032**（pythonw，无控制台） |
| 业务连续性 | 8080/8081/8774 全程 100% 在线；7 个采样点里 watchdog 健康 85.71%（1 点 stale），无连续≥2 点事故 |
| 证据 | `docs/reports/hybrid_stability_selfheal_test_20261128.json` |

结论：**外部守护被杀后，App 内建线程能在 ≤60s 巡检周期内自愈**；业务服务不断链。
这是主动故障注入，不是随机事故。

---

## 4. 运行边界（必须知道）

1. **纯 CPU 跑 35B**：decode ≈ **2.8 tok/s**、prefill ≈ **3.2 tok/s**（21 token prompt + 4 token 回答 6.7s）。
   复杂任务会慢，这是 6GB 卡 + 22GB 模型的物理约束，不是链路故障。
2. **GPU 只剩约 200MiB**（长稳采样 min 值见证据）：8772（约 4.2GB）+ rag_embed（1.1GB）已占满；CUDA llama 不启用。
   LodeDB 用 torch CUDA 回退（onnxruntime-gpu 报 CUDA 13 缺 DLL，但不影响 `effective_device=cuda`）。
3. **0.5B 快通道能力有限**：Forge 直连 1+1 答 3；因此任务复杂度含算术/推理线索时强制走 35B。
4. **DNT 默认关**：`dnt_phase.available=true, enabled=false`；要开需给 App 进程 `DNT_SA=1` 并重启。
   不阻塞混合链，但「验证闸」层默认不在线，这是设计选择，不是漏接。
5. **开机自启已存在（不是本次新增）**：Startup 里有 `Meta-DGTF-后台服务.lnk`
   → `pythonw dgtf_app/launcher.py --start --no-browser` → App → `hybrid_chain_supervisor`
   启动时 ensure watchdog；因此重启后随 App 自启。若 App 未自启，手动
   `scripts/hybrid_chain_up.cmd`（或 `hybrid_deploy.py --activate` 的 once 模式）。
   当前 watchdog PID 4784/17936；服务 8080 PID 15784、8081 PID 25264、8774 PID 24752；
   App 03:33 重启后 PID 24688（parent 27100），已加载 `hybrid_chain_supervisor` 自愈线程。
   watchdog/sidecar 均为 pythonw（无控制台），避免发版门禁或终端 Ctrl+C 连带打断。
6. **global_overlay 指向 llama**：S5 判据锁定的语义；无任务的 SA/全局调用会走 35B，可能变慢。
   任务路径有复杂度路由，简单任务不受影响；后续若 SA 交互延迟不可接受，需要单独评估
   global_overlay 的默认上游（会改动 S5 判据，需走判据变更评审）。

---

## 5. 复现 / 运维

```powershell
cd "D:/Meta-DGTF-道生三阶模型"
$PY = "local_model/envs/dgtf_llm_env/Scripts/python.exe"

# 1) 常驻拉起（WMI，脱离当前终端）
cmd /c scripts\hybrid_chain_up.cmd

# 2) 状态
$PY scripts/hybrid_chain_watchdog.py --status
$PY scripts/hybrid_deploy.py --status

# 3) 激活/回退（模式文件；App 下一条请求生效）
$PY scripts/hybrid_deploy.py --activate --policy balanced
$PY scripts/hybrid_deploy.py --deactivate

# 4) 四行冒烟（最终交付标准）
$PY scripts/hybrid_smoke_test.py
# 5) 判据
$PY scripts/test_hybrid_chain.py
$PY scripts/test_hybrid_ecosystem.py
$PY scripts/test_hybrid_deploy_mode.py
$PY scripts/test_hybrid_chain_watchdog.py
$PY scripts/test_hybrid_chain_supervisor.py
$PY dgtf_app/test_local_chain.py

# 6) 长稳观测（无头；也可用 pythonw + WMI 后台跑）
$PY scripts/hybrid_stability_monitor.py --interval 30 --duration 3600
$PY scripts/hybrid_stability_monitor.py --summary-only
# 7) 最终封版（长稳窗口结束后；汇总 + 四行冒烟 + D1–D10）
$PY scripts/hybrid_finalize.py --min-samples 60 --samples dgtf_memory/hybrid_stability_samples_run3.jsonl
# 或分步：$PY scripts/hybrid_delivery_check.py --min-samples 60
```

---

## 6. 下一步（按优先级）

1. ~~**App 内建 Meta-DGTF 混合链守护线程**~~ → 已完成：`hybrid_chain_supervisor` 启动 ensure + 每 60s 复查。
2. ~~**看门狗开机自启**~~ → 已确认：Startup `Meta-DGTF-后台服务.lnk` 启动 launcher → App → `hybrid_chain_supervisor` ensure watchdog；无需新增计划任务。
3. **DNT 上线决策**：`DNT_SA=1` 下跑一遍 SA 真任务，确认 meta 可审计且答案逐字不变，
   再决定是否设为混合模式默认。
4. **长稳观测**：已启动无头观测器，连续 30–60 分钟采样 5 个必需服务 + App 兼容面 +
   watchdog 心跳 + GPU/内存；汇总在 `docs/reports/hybrid_stability_latest.json`。
5. **global_overlay 策略评估**：见边界 6，若 SA 交互延迟超预算，评审 S5 语义后再动。
