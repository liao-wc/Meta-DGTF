# App V2.16.125（2026-11-28）

主题：严格打法迁移 —— 停 0.5B，快速通道 Qwen3-4B + Ollama，主推理 35B CUDA MoE offload。

## 本版改动

- **0.5B 旧链退役**：hybrid 下 `local_chain.resolve_mode()` 默认 `off`，不再拉起 8772/8773；
  autonomy guard 增加 `legacy_0_5b_retired` 判断，避免旧兜底复活；显式 `legacy_0_5b=true` 可回滚。
- **快速通道**：Ollama 0.40.18 + `qwen3:4b-instruct-cpu`（Qwen3-4B，`num_gpu=0` CPU pinned）；
  Forge 8081 → `http://127.0.0.1:11434/v1`；热态 1+1 返回 "2" 约 279ms。
- **主推理**：官方 llama.cpp b12811 CUDA + `-ngl 99 --n-cpu-moe 40`，Qwen3.6-35B-A3B；
  1+1 返回 "2" 约 2.9s；wackMall-hybrid 源码/CMake/CUDA 配置与本地 MSVC atomics 补丁已完成，构建中。
- **生态兼容面**：要求件改为 forge/ollama/lodedb/llama；0.5B 8772/8773 仅 legacy；
  清单 10/10（forge、ollama、fast_chain、llama、lodedb、sidecar、11 层、engine wiring、skills、status）。
- **测试/交付**：四行冒烟改为 35B CUDA + Forge→4B + LodeDB + microAgents；hybrid S1–S11 适配；
  长稳观测必需件改为 forge/llama/lodedb/ollama；最终 `hybrid_finalize.py --min-samples 60`。

## 兼容性

- App 2.16.124 → 2.16.125。
- 默认 legacy 判据不变；32 chat golden / 11 层契约不动。
- 旧 0.5B 的 LoRA stage（self_check/dual_judge/route）随旧链退役；hybrid 任务直接走 Forge/4B 或 35B。

## 边界

- 4B 快通道 100% CPU：35B CUDA 已占约 3.5GB，6GB 卡无法同时全放 GPU；CPU 热态短答 <0.3s。
- 35B 官方 CUDA 实测 decode 约 3.19 tok/s；wackMall 的 45 tok/s 目标依赖构建成功后替换。
- wackMall 本地构建补丁仅用于本机编译，不改上游、不提交。

详见 `docs/playbook_migration_20261128.md`。
