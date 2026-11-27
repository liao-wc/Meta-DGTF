# App V2.16.123（2026-11-28）

主题：WorkBuddy 纯本地生态链路 · 混合系统模式真实部署（全链路接通 + 动态路由 + 常驻守护）。

## 本版改动

- **混合系统模式上线（控制面）**：`dgtf_memory/workbuddy_chain_mode.json` 置为
  `hybrid / auto=1 / balanced / global_overlay=1`；App 下一条请求生效，无需重启。
  回退一键：`python scripts/workbuddy_deploy.py --deactivate`。
- **任务级动态路由（真实引擎任务）**：
  - 简单任务 → `8081 Forge → 8773 shim → 8772 Qwen2.5-0.5B + 4 LoRA`；
  - 复杂任务（算术/推理/多步/长文本）→ `8080 llama-server Qwen3.6-35B-A3B`；
  - 路由结果写进 `runs/<id>.yaml`，可审计；无任务时按 auto/balanced 选择。
- **llama.cpp 35B 上线（CPU）**：
  - `start_llama_server.py` 新增 VRAM 自适应：空闲显存 <3500MB 自动选 CPU 版，
    避免 6GB 卡 OOM；本机只剩 376–405MB，实测选 `tools/llama-cpu`。
  - 默认 `--reasoning-budget 0`：CPU 上 35B 约 2.8 tok/s，先把 thinking 预算压到 0；
    1+1 从 16s 空 content 变为 **6.7s 返回 "2"**。
- **常驻守护**：新增 `scripts/workbuddy_chain_up.cmd` + `workbuddy_chain_watchdog.py`，
  通过 WMI 脱离会话进程树常驻；8080/8081/8774 掉线自动拉起（grace + 退避）。
- **编排层补齐**：App Python313 安装 microAgents 1.3.6（仅 requests/urllib3 依赖），
  `orchestration.available=true`；8 个 SA 工具 → microAgents schema 桥接可用。
- **只读兼容面**：`/api/self/workbuddy_ecosystem` 返回 10 项部署清单、兼容矩阵、
  动态调优计划；缺服务/缺包一律 degraded/off，不报假绿。
- **App 运行时接线**：`engine_runner` 任务级 override、`params.effective_flat` 全局
  overlay、`llm_credentials` 本地 base_url、`retrieval` LodeDB 优先、SA 工具面 skills 门控。

## 兼容性

- App 版本由 2.16.122 bump 到 2.16.123（pre-commit 门禁要求）。
- 默认 legacy 零行为变化：`DGTF_LOCAL_CHAIN` 未设/legacy 时覆盖为空；32 个 chat golden
  case 逐字不变；11 层 `contracts.LAYERS` 未改。
- 判据：本地链路 **43/0**、SA architecture/chat parity/run/dispatch/engine takeover **5/5**、
  混合链 **S1–S11 全 PASS**、WorkBuddy 生态/部署模式/守护 **全 PASS**、新增 6 个单测 PASS。

## 边界

- 35B 是 CPU 推理（decode ≈2.8 tok/s），复杂任务慢是物理约束；GPU 只剩 376MiB 给 llama。
- 0.5B 快通道能力有限（1+1 直连答 3），算术/推理线索强制走 35B。
- DNT 默认关（`DNT_SA=0`）；开启需给 App 进程设 `DNT_SA=1` 并重启，不阻塞链路。
- watchdog 由 WMI 常驻但非开机自启；重启机器后需跑一次 `scripts/workbuddy_chain_up.cmd`。
- global_overlay 指向 llama 是 S5 既有语义；无任务 SA/全局调用可能变慢，后续单独评估。

详见 `docs/workbuddy_hybrid_deploy_20261128.md` 与
`docs/reports/workbuddy_hybrid_deploy_latest.json`。
