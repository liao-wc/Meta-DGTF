# App V2.16.122（2026-11-27）

主题：混合本地链路 + DNT 五原语接入 SA 的 L5 执行形状。

## 本版改动

- **混合链路**：新增 `dgtf_app/hybrid_chain.py`，`DGTF_LOCAL_CHAIN=legacy|hybrid` 开关。
  - 默认 `legacy`，产出零覆盖，现有 8773→8772 链路与全部判据零行为变化；
  - `hybrid` 模式走 `8081(Forge Guardrails) → 8773(shim) → 8772(推理)`，并提供四通道健康快照。
  - `/api/health` 新增 `hybrid_chain` 读数（只加字段，不改现有字段）。

- **GPU 向量检索**：`dgtf_arch/retrieval.py` 在 hybrid 下优先用 LodeDB(`effective_device=cuda`)；
  若回退到 CPU 直接返回空，绝不拿 CPU 结果冒充。架构内核不 import `dgtf_app`（判据红线）。

- **DNT 接入 SA**：新增 `dgtf_arch/dnt_phase.py`，把五原语落成软件代理：
  `&` 支撑度分歧 / `0` 三态留白 / `1` commit 三态 / `ing` 新颖性饱和 / `/` 正向许可。
  `DNT_SA=1` 时只在 L5 的 `engine_result.meta` 挂 `dnt` 片段，不改 answer/backend/stop_reason。

## 兼容性

- App 版本从 2.16.121 bump 到 2.16.122（pre-commit 门禁要求）。
- 11 层架构契约、`contracts.LAYERS`、32 个 chat golden case 逐字不变。
- 本地链路判据 43/43、shim 36/36、cap 23/23；SA 五判据全 PASS。
- 新增 `scripts/test_hybrid_chain.py` S1–S7 全 PASS。

## 边界

- 链接原文（DeepSeek share `vz0spvku5mwvicnn9j`）是 Linux + CUDA 编译脚本；
  本机 Windows 无 WSL/cmake/nvcc，按用户确认改走 Windows 原生适配。
- Ollama 与 21GB Qwen3.6-35B-A3B 未落地；microAgents 已安装但未真正编排；
  hybrid 是可选开关而非默认。

详见 `docs/hybrid_chain_20261127.md`。
