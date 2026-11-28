# 全局混合能力测试报告（2026-11-28 13:00）

## 结论

**GLOBAL COMPAT PASS 16/16；LOCAL-ONLY GUARD PASS；FAST GATE PASS 42/FAIL 0；真实故障注入 PASS；四行冒烟 PASS 4/4；FINAL ACCEPTANCE PASS。**

## 1. 全局兼容自检（16 项）

命令：`python scripts/hybrid_global_compat_check.py`

| # | 检查 | 结果 | 关键读数 |
|---|---|---|---|
| 1 | ports_required | PASS | 8080/8081/11434/8774/8765 全开 |
| 2 | retired_0_5b | PASS | 8772/8773 关闭 |
| 3 | app_health | PASS | 2.16.129，hybrid，local off |
| 4 | ecosystem | PASS | 10/10，blocking=[] |
| 5 | lane_simple | PASS | 简单任务 → 8081/4B |
| 6 | lane_complex | PASS | 复杂任务 → 8080/35B |
| 7 | engine_simple | PASS | override 8081/4B |
| 8 | engine_complex | PASS | override 8080/35B |
| 9 | fast_forge_4b | PASS | 1+1 有内容，热态约 0.6s |
| 10 | main_wackmall_35b | PASS | 1+1 有内容，约 1.2s |
| 11 | lodedb_cuda | PASS | device=cuda |
| 12 | micro_agents | PASS | 0.1.0 / 8 tools |
| 13 | sa_global_lane | PASS | 8080 / qwen3.6-35b-a3b |
| 14 | headless | PASS | 全链路可见窗口=0 |
| 15 | three_lane_hybrid | PASS | local_hybrid + remote + dsh + workbuddy 共存；cloud/external 开关生效 |
| 16 | retired_ports | PASS | 0.5B 端口无监听 |

证据：[hybrid_global_compat_latest.json](<docs/reports/hybrid_global_compat_latest.json>)

## 2. 引擎真实路由（生产 yaml）

| 任务 | yaml base_url | model | 结果 |
|---|---|---|---|
| 简单：`3+3等于几？只输出数字` | `http://127.0.0.1:8081/v1` | `qwen3:4b-instruct-cpu` | PASS |
| 复杂：架构取舍/证据链/多步路径 | `http://127.0.0.1:8080/v1` | `qwen3.6-35b-a3b` | PASS |

## 3. SA / 引擎测试

- SA architecture contract：PASS
- SA engine takeover（10 checks）：PASS
- SA dynamic dispatch：PASS
- SA chat golden（32 cases，final/backend/stop_reason/11 layers 全等）：PASS
- SA official capability：PASS
- SA all capabilities：PASS
- engine bridge：0 FAIL
- minimal engine wiring：0 FAIL
- SA arch_e2e / run_contract / process_view / daemon_supervisor(23/0) / vision / voice_webtools / autonomy_gaps(8/8)：全部 PASS

## 4. 混合生态测试

- `test_hybrid_chain.py`：PASS（S1–S11，含 35B 与 Forge→4B）
- `test_hybrid_select_failover.py`：PASS
- `test_hybrid_ecosystem.py`：PASS
- `test_hybrid_chain_watchdog.py`：PASS
- `test_hybrid_chain_supervisor.py`：PASS
- `test_hybrid_deploy_mode.py`：PASS（S4 已改为短算术→4B）
- `test_workbuddy_skills.py`：PASS
- `test_lodedb_bridge.py`：PASS

## 5. 真实故障注入

命令：`python scripts/test_hybrid_live_failover.py --timeout 240`

| 步 | 读数 |
|---|---|
| before | selection=llama / 8080 |
| kill | 杀掉 8080 llama-server |
| fallback | selection=forge / 8081（32.8s 后） |
| recovery | 8080 恢复（121.1s，负载相关） |
| restored | selection=llama / 8080（138.1s） |

结果：**LIVE FAILOVER PASS**；证据 [hybrid_live_failover_20261128.json](<docs/reports/hybrid_live_failover_20261128.json>)。

## 6. 全项目 gate / 最终验收

- `fast_gate.py`：**PASS 42 / FAIL 0**。
- `hybrid_smoke_test.py`：**PASS 4/4**。
- `hybrid_finalize.py --min-samples 60`：**FINAL ACCEPTANCE PASS**，长稳 + 冒烟 + D1–D10 + 全局兼容 16/16 + 基础模型 8/8 五步全 PASS。
- 长稳 run8：65 采样、required/app/watchdog 100%、incidents=0。

## 6.1 三车道 hybrid 与纯本地硬门

- `test_hybrid_all_lanes.py`：PASS。默认 local_hybrid + remote + dsh + workbuddy 全注册；
  `DGTF_DISABLE_CLOUD` 只关云、`DGTF_DISABLE_EXTERNAL` 只关外部、`DGTF_LOCAL_ONLY` 只留本地。
- `DGTF_LLM_LANE=cloud` 时 `llm_credentials.base_url()` 走云 API；默认 local。
### 纯本地硬门（显式 `DGTF_LOCAL_ONLY=1`）

- `scripts/test_local_only_guard.py`：PASS。
- local-only registry 名称：actions/dry/engine/local_hybrid/mission/planned_actions；无 remote/dsh/deepseek_web/workbuddy。
- LocalHybridBackend 实测回答：`local_hybrid answer: 2 note: 本地混合（Forge 4B）`。
- SA `dgtf_arch.run` 在 local-only 环境实跑简单题：ok=True、answer=2，registry 仅本地后端。

## 6.2 基础模型兼容（8 项）

命令：`python scripts/base_model_compat_check.py`

| 检查 | 结果 | 读数 |
|---|---|---|
| main_models | PASS | `qwen3.6-35b-a3b` |
| main_chat | PASS | content=2，约 1.0s |
| main_stream | PASS | SSE content=OK，约 0.7s |
| main_json | PASS | `{"ok": true}` |
| fast_models | PASS | `qwen3:4b-instruct-cpu` 等 |
| fast_chat | PASS | content=2，约 258ms |
| fast_stream | PASS | SSE content=OK，约 255ms |
| fast_cpu_pinned | PASS | `size_vram=0`（100% CPU） |

证据：[base_model_compat_latest.json](<docs/reports/base_model_compat_latest.json>)。

## 7. 动态路由修正

- 旧逻辑：含数字的短算术 +0.5 复杂度，强制 35B。
- 新逻辑：4B 快通道替换 0.5B 后，短算术不再强制升级；仅长题干数学轻微加权。
- 结果：`3+3` 走 8081/4B；长架构题走 8080/35B；`test_hybrid_deploy_mode` S4 同步更新。

## 8. 边界

- 4B CPU pinned（35B 占约 5.7GB 显存）。
- 35B S28/W0 decode 11–16 tok/s；DFlash/MTP 与当前 GGUF 不兼容。
- App 生态读接口平均约 6.8s，不阻塞 75s 采样。
