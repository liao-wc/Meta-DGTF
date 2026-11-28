# 严格打法迁移：停 0.5B，4B Ollama 快通道 + 35B CUDA 主推理（2026-11-28 04:30）

## 1. 指令

用户明确：停掉 0.5B；主推理和快速通道严格按照分享打法实现；一切以这套打法为主。

## 2. 已执行

| 项 | 变更 |
|---|---|
| 0.5B 旧链 | 已停 8772/8773；`local_chain.resolve_mode()` 在 hybrid 下默认 `off`；autonomy guard 增加 `legacy_0_5b_retired` 判断，不再兜底拉起 |
| 快速通道 | Ollama 0.40.18 + `qwen3:4b-instruct-cpu`（Qwen3-4B，CPU pinned）；Forge 8081 → `http://127.0.0.1:11434/v1` |
| 主推理 | 官方 llama.cpp b12811 CUDA，Qwen3.6-35B-A3B UD-Q4_K_M，`-ngl 99 --n-cpu-moe 40` |
| 检索 | LodeDB 8774（CUDA MiniLM）不变 |
| 编排 | microAgents 1.3.6 + 8 工具桥不变 |
| 验证 | Forge 护栏 + DNT（默认 meta）+ 引擎质量门 |
| 控制面 | `dgtf_memory/hybrid_chain_mode.json` hybrid / auto / balanced / global_overlay |

## 3. 真实读数

| 项 | 读数 |
|---|---|
| 四行冒烟 | **PASS 4/4**（35B content='2'；Forge 4B choices=1；LodeDB cuda+原文；microAgents+11 层+DNT） |
| 生态清单 | **10/10**；`hybrid_ready=true / sa_ready=true / blocking=[]` |
| Forge → 4B | 1+1 返回 "2"，热态 **279ms**；冷启动约 4.6s（模型加载 3.8s） |
| 35B CUDA | 1+1 返回 "2"，**2937ms**（prompt 9.1 tok/s / decode 3.19 tok/s） |
| GPU | 35B CUDA 约 3.5GB + LodeDB + 桌面；free 约 **2.4GB**（远好于 0.5B 时的 46MiB） |
| 端口 | 8765 App / 8080 llama CUDA / 8081 Forge / 11434 Ollama / 8774 LodeDB；8772/8773 已停 |

## 4. wackMall-hybrid 编译状态

严格打法的主力引擎是 `antibyte/llama-wackMall-hybrid`。本机已：

- 通过 gh-proxy 下载完整源码（37.7MB，src/tools/vendor 齐全）
- CMake + VS2022 BuildTools + CUDA 12.6 + Ninja 配置成功（sm_75）
- 发现 MSVC 14.44 与 fork 的 C11 atomics 不兼容（`vcruntime_c11_stdatomic.h` / `__c11_atomic_*`）
- 已对本地 `ggml-cpu.c` 做 **MSVC C11 atomics 兼容补丁**（仅本地构建，不改上游、不提交）
- 继续以 `BUILD_SHARED_LIBS=OFF` 静态链接构建中；成功后用 `start1660` 等价参数替换 8080 主推理

在 wackMall 构建成功前，主推理用官方 llama.cpp CUDA 的 MoE offload；两者都是「注意力/非专家上卡 + 专家 CPU」的同一打法，区别是 wackMall 的固定+热专家槽调度（目标 45 tok/s）。

## 5. 边界

1. 4B 快通道当前 100% CPU：35B CUDA 已占 3.5GB，6GB 卡无法同时把 4B 全放 GPU；CPU Q4 热态足够快（短答 279ms）。
2. 35B 官方 CUDA 实测 decode 3.19 tok/s（专家在 CPU），仍远低于 wackMall 目标 45 tok/s；wackMall 构建是当前唯一实质性能缺口。
3. DNT 默认关（仅 meta）；不阻塞链路。
4. 0.5B 的 LoRA stage（self_check/dual_judge/route）已随旧链退役；引擎 hybrid 任务改为直接请求 Forge/4B 或 35B。

## 6. 回滚

```powershell
# 临时恢复旧 0.5B（不推荐）
# 1) 在 dgtf_memory/hybrid_chain_mode.json 加 "legacy_0_5b": true
# 2) 启动 App 时显式 --local-chain-watchdog on
# 3) 手动启动 8772/8773（local_chain.service_start_cmd/shim_start_cmd）
```

## 7. 下一步

- wackMall 静态构建完成 → 用 start1660 等价参数在 8082 基准；达标记则替换 8080，否则保留官方 CUDA。
- 重新跑 45–60 分钟长稳（必需件改为 forge/llama/lodedb/ollama）。
- 最终 `hybrid_finalize.py --min-samples 60` + 交付报告封版。

## 8. wackMall 构建结果（05:15 更新）

MSVC C11 atomics 兼容补丁 + 静态链接后，`llama-server.exe` **构建成功**（164.2 MB，fg 3675）。
为绕开 wackMall 在 Windows 上对非 ASCII 路径的文件打开限制，模型/模板/画像放到 ASCII 目录 `D:\dgtf_local`（模型用同盘硬链接，不复制 22GB）。

实测（`scripts/local_model/start_wackmall.py`，S=28 / W=0 auto-fit，2.06 GiB pinned，profile=specialist）：

| 项 | 读数 |
|---|---|
| 1+1 | 2548 ms，content='2'，decode **16.2 tok/s** |
| 30 token 解释 | 3876 ms，decode **11.24 tok/s** |
| 官方 llama.cpp CUDA 对照 | decode 3.19 tok/s |
| GPU | 5692 MiB used / 275 MiB free |
| `/v1/models` | alias `qwen3.6-35b-a3b` |

结论：主推理已切到 wackMall-hybrid，decode 比官方 CUDA 快约 **3.5–5x**；45 tok/s 目标仍依赖 DFlash draft + W8，本机未下载 draft 且 6GB 显存只剩 275MiB，暂不开启。
watchdog 的 llama target 已改为 `start_wackmall.py`（二进制缺失时回退官方 `start_llama_server.py`）。

## 9. SA / 引擎 / 全局接线（05:30 实测）

| 入口 | 实际后端 | 证据 |
|---|---|---|
| SA / agent_console / dual_review / library 全局凭据 | `http://127.0.0.1:8080/v1`，model `qwen3.6-35b-a3b`（wackMall 35B 质量通道） | `/api/super_agent/llm_credentials` |
| App 引擎简单任务 | `http://127.0.0.1:8081/v1`，model `qwen3:4b-instruct-cpu` | task yaml `20261128_043350_dcc9f4` |
| App 引擎复杂任务 | `http://127.0.0.1:8080/v1`，model `qwen3.6-35b-a3b` | task yaml `20261128_051629_c9ffa2` |
| SA/引擎检索 | LodeDB 8774 CUDA | four-line smoke S3 |
| 编排 | microAgents 8 工具 + 11 层契约 | smoke S4 / hybrid S5-S10 |
| 快通道护栏 | Forge 8081 + DNT（默认 meta） | Forge warm 279ms；DNT 三态测试 |

结论：SA/全局走 35B 质量通道，引擎按任务复杂度在 4B/35B 间路由；没有第二套云/旧 0.5B 旁路。

## 10. 投机解码尝试与边界（05:28）

- `abhinand/Qwen3.6-35B-A3B-DFlash-GGUF` Q4_K_M（292MB）下载成功，但 GGUF **缺 `target_layers`**，wackMall 拒绝加载。
- `aminya/Qwen3.6-35B-A3B-DFlash2-GGUF` Q4_K_M（300MB）有 `target_layers`，但张量数 69≠96，wackMall 拒绝加载。
- 尝试目标模型自带 MTP：`--spec-type draft-mtp` 报 **model doesn't contain MTP layers**。
- 结论：当前 `Qwen3.6-35B-A3B-UD-Q4_K_M.gguf` 不含 MTP/NextN 层，且公开 DFlash GGUF 与本 wackMall 版本格式不匹配；投机解码暂不可用。
- 保留 S28/W0（profile 生效，seed coverage 63.3%）；baseline decode 11–16 tok/s，已是官方 CUDA 的 3.5–5x。
- 若后续拿到 start1660 同款 DFlash GGUF（含 `target_layers`、96 张量），可按 `start_wackmall.py --draft-model ...` 直接开启。

## 11. 最终验收（06:10）

- run8 长稳：65 采样 / 2369.7s；required 100%、app 100%、watchdog 100%、incidents 0。
- 四行冒烟 PASS 4/4；交付自检 D1–D10 PASS；**FINAL ACCEPTANCE PASS**。
- 交付报告：`docs/reports/严格打法最终交付_20261128.md`。
- 最终证据：`docs/reports/hybrid_final_acceptance_latest.json/.txt`、`hybrid_stability_latest.json`。
