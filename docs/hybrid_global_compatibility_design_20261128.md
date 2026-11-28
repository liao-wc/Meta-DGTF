# 全局混合模式兼容设计（2026-11-28）

## 1. 目标

让 App / SA / 引擎 / 检索 / 编排 / 守护 / 审计全部落在**同一套纯本地混合链路**上，并按任务复杂度动态选 4B 快通道或 35B 主推理；任何单点故障不得假成功，必须回退或明确报错。

## 2. 分层兼容矩阵

| 层 | 组件 | hybrid 接法 | 不可用语义 |
|---|---|---|---|
| L0 控制面 | App server / 部署文件 | hybrid / auto / balanced / global_overlay | legacy 模式零行为变化 |
| L1 路由 | `hybrid_chain.select/engine_overrides` | 任务复杂度 + 健康探测 + 预算过滤 | 全部不可用 → 显式上游/失败，不伪造 |
| L2 快通道 | Forge 8081 → Ollama 11434（Qwen3-4B CPU） | 简单/短任务 | Forge 失败 → 35B；两路都失败 → 报错 |
| L3 主推理 | wackMall-hybrid 8080（Qwen3.6-35B-A3B） | 复杂/长任务 + SA/全局质量通道 | 掉线 → watchdog 150s 内拉起；期间回退 4B |
| L4 检索 | LodeDB 8774 CUDA | SA/引擎 RAG | CPU 嵌入明确拒绝，不静默降级 |
| L5 编排 | microAgents + SA 11 层契约 | 工具/多 Agent | 契约测试失败即阻塞发布 |
| L6 护栏/验证 | Forge 护栏 + DNT（meta 默认） | 快/慢通道共用 | DNT 不阻断；质量门独立 |
| L7 观测/审计 | watchdog state、stability JSONL、global compat JSON | 全程 | 单点抖动只留痕，连续 ≥2 才计事故 |
| L8 部署/无头 | Startup launcher / watchdog / pythonw | 全链路 | 可见窗口=0；D10 审计 |

## 3. 动态路由

- 入口：`hybrid_chain.complexity(task)`（0..1）+ `select(task=...)` + `engine_overrides(task=...)`。
- **简单/短/短算术**：复杂度 < 0.45 → 4B 快通道（Forge 8081）。
- **复杂/多步/长文/证据链/方案取舍**：复杂度 ≥ 0.45 → 35B 主推理（8080）。
- 2026-11-28 修正：旧逻辑把任何含数字的短算术 +0.5 强制升级 35B；4B 快通道已替换 0.5B，短算术不再强制升级，只有长题干数学才轻微加权。
- SA/全局凭据：`/api/super_agent/llm_credentials` → 8080 35B（质量通道）；引擎任务按上述复杂度动态。
- 生产实测：`3+3等于几？` → 8081 / qwen3:4b-instruct-cpu；长架构题 → 8080 / qwen3.6-35b-a3b。

## 4. 故障与降级

| 故障 | 行为 | 证据 |
|---|---|---|
| 8080 被杀 | 选择立即回退 forge；watchdog 在负载下 32.8–138s 恢复 8080；选择回 llama | [hybrid_live_failover_20261128.json](<docs/reports/hybrid_live_failover_20261128.json>) |
| 8081 不可用 | 选择回 llama；任务变慢但不假成功 | `test_hybrid_select_failover` |
| 全部不可用 | 显式上游 + `no_healthy_candidate`，不伪造 | `hybrid_chain.select` |
| App 崩溃 | 外部 supervisor 拉起，watchdog state 续接 | `test_hybrid_chain_supervisor` |
| 0.5B 残留 | hybrid 下 local_chain off / guard 不兜底 | `test_hybrid_ecosystem` |

## 5. 兼容性判据

- `hybrid_ecosystem` 清单 10/10：Forge、Ollama、fast_chain、llama、LodeDB、sidecar、SA 11 层、engine wiring、skills、status。
- 必需服务：8080/8081/11434/8774/8765；退役 8772/8773 必须关闭。
- 安全/质量：LodeDB 必须 cuda；Forge 护栏；SA 32 chat golden、11 层契约、engine takeover 不回归。
- 无头：所有链路 PID 可见窗口为 0；D10。

## 5.1 三车道 hybrid（2026-11-28 最新）

- 默认 hybrid = **本地 + 外部工具 + 云 API** 三车道全部参与，本地优先；不再默认 local-only。
- 部署字段：`cloud_enabled` / `external_enabled` / `local_only` / `llm_lane`；
  env：`DGTF_ALLOW_CLOUD` / `DGTF_DISABLE_CLOUD` / `DGTF_DISABLE_EXTERNAL` /
  `DGTF_LOCAL_ONLY` / `DGTF_LLM_LANE`。
- `LocalHybridBackend` 在 hybrid 下始终注册；SA registry 按车道开关注册
  remote/dsh/workbuddy/deepseek_web（默认全开）。
- 本地 LLM 默认 `llm_lane=local`；`DGTF_LLM_LANE=cloud` 显式走云 API。
- 纯本地硬门仍保留：`DGTF_LOCAL_ONLY=1` → 只注册本地后端，云/外部禁用。

## 6. 测试矩阵（本轮实测）

| 组 | 用例 | 结果 |
|---|---|---|
| 全局兼容 | `hybrid_global_compat_check.py` 16 项 | PASS 16/16 |
| 三车道 hybrid | `test_hybrid_all_lanes.py` | PASS（local_hybrid + remote + dsh + workbuddy 共存） |
| 纯本地硬门 | `test_local_only_guard.py` | PASS（显式 LOCAL_ONLY 时只留本地；4B answer=2） |
| 基础模型 | `base_model_compat_check.py` 8 项 | PASS（35B/4B chat/stream/JSON/4B CPU pinned） |
| 混合/Meta-DGTF | hybrid_chain / select_failover / ecosystem / watchdog / supervisor / deploy_mode / skills / lodedb | PASS 8/8 |
| SA/引擎 | architecture_contract / engine_takeover / dispatch / chat_parity(32) / official / all_capabilities / engine_bridge / minimal_wiring | PASS 8/8 |
| SA 扩展 | arch_e2e / run_contract / process_view / daemon_supervisor / vision / voice_webtools / autonomy_gaps | PASS 7/7 |
| 真实故障注入 | kill 8080 → 回退 → 32.8–138s 恢复 → 回 llama | PASS |
| 全项目 gate | `fast_gate.py` | PASS 42 / FAIL 0 |
| 冒烟 | 四行 | PASS 4/4 |
| 最终验收 | 长稳 + 冒烟 + D1–D10 + 全局兼容 + 基础模型 | PASS |

## 7. 边界

1. 4B 快通道 CPU pinned：35B wackMall 已占约 5.7GB，6GB 卡无法同时全放 4B。
2. 35B 当前 S28/W0，decode 11–16 tok/s；DFlash/DFlash2/MTP 与当前 GGUF 不兼容，投机解码未启用。
3. App 生态读接口平均约 6.8s（功能面大）；不阻塞 75s 采样。
4. SA/全局默认 35B 质量通道；高频简单请求由引擎任务级路由到 4B。

## 8. 复现

```powershell
python scripts/hybrid_global_compat_check.py
python scripts/hybrid_finalize.py --min-samples 60
python fast_gate.py
```
