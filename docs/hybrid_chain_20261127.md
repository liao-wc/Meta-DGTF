# 混合本地链路 + DNT 接入 SA · 交付记录

日期：2026-11-27
来源：DeepSeek 分享 `vz0spvku5mwvicnn9j`（Linux + 1660 Ti 6GB 本地混合 AI 部署提示词）

---

## 1. 为什么没有照抄链接

链接里的组件**全部真实存在**（已核实）：

| 组件 | 核实结果 |
|---|---|
| `antibyte/llama-wackMall-hybrid` | 真实 GitHub 仓库，llama.cpp fork，针对 1660 Ti 6GB 的 expert-granular MoE offload |
| `Qwen3.6-35B-A3B` | 真实，35B 总参 / 3B 激活 MoE，UD-Q4_K_M GGUF 约 21GB |
| `lodedb` | PyPI 2.3.2，嵌入式向量库，GPU 嵌入 |
| `forge-guardrails` | PyPI 0.10.2，自托管 LLM 护栏代理 |
| `microAgents` | PyPI 1.3.6，轻量编排框架 |

但链接给的是 **Linux + CUDA 编译脚本**，本机是 **Windows + Git Bash**：

| 链接前置 | 本机实测 |
|---|---|
| WSL | 未安装 |
| cmake / gcc / nvcc | 全部没有 |
| Ollama | 未安装；winget 下载被 GitHub 阻断（`0x80072efd`），gh-proxy 镜像仅 80KB/s（200MB 要 40 分钟） |
| CUDA toolkit | 无，无法编译 `llama-wackMall-hybrid`（sm_75） |
| llama-cpp-python cp313 Windows wheel | PyPI 无预编译 wheel，同样要编译 |

**结论**：在 Windows 上照抄会卡在第一步。按用户确认的"Windows 原生适配"路线，改用**现有 8772 推理后端**（torch + Qwen2.5-0.5B + 4 个 LoRA），把链接里真正有架构价值的三件东西（Forge 护栏 / LodeDB GPU 嵌入 / microAgents 编排）接进来。

---

## 2. 实际交付的链路

```
legacy（默认，判据不动）
  App/引擎 → 8773(openai_shim) → 8772(torch 推理 + stage LoRA)

hybrid（DGTF_LOCAL_CHAIN=hybrid）
  App/引擎 → 8081(Forge Guardrails Proxy) → 8773(shim) → 8772(推理)
                    │
                    └─ LodeDB(cuda 嵌入) → SA L5 检索源
                    └─ microAgents        → 编排层（已装，待接线）
```

新增文件：
- `dgtf_app/hybrid_chain.py` — 开关 + 四通道健康快照 + 隔离的预设覆盖
- `scripts/test_hybrid_chain.py` — 七条判据（S1–S7）
- `dgtf_super_agent/src/dgtf_arch/dnt_phase.py` — DNT 五原语的软件代理

改动文件：
- `dgtf_app/server.py` — `/api/health` 新增 `hybrid_chain` 读数（只加字段，不改现有字段）
- `dgtf_super_agent/src/dgtf_arch/retrieval.py` — hybrid 模式优先用 LodeDB(cuda) 检索
- `dgtf_super_agent/src/dgtf_arch/engine.py` — L5 返回前可选挂 `meta["dnt"]`（DNT_SA=1）
- `configs/本地模型-全链路.yaml` — 用生成源重生成（修复既有的 `answer_assembly` 漂移）

---

## 3. 关键约束（都没破）

1. **默认 legacy**：`DGTF_LOCAL_CHAIN` 未设或为 legacy 时，`hybrid_chain.preset_overrides()` 返回 `{}`，检索走原 `local` 源。
2. **11 层契约不动**：`contracts.LAYERS` 一个字没改，`test_sa_architecture_contract` PASS。
3. **chat 逐字不变**：`test_sa_chat_parity` 32 cases PASS；`DNT_SA=0` 时 L5 无 `meta.dnt`。
4. **架构内核不依赖 App**：判据禁止 `dgtf_arch/*.py` import `dgtf_app`——retrieval 里改为只读环境变量 + 直接 import `lodedb`，PASS。
5. **嵌入不静默回退 CPU**：`effective_device != "cuda"` 直接返回空，不拿 CPU 结果冒充。
6. **不写历史 / 不写 outputs / 不改判据语义**。

---

## 4. 安装过程中踩的坑（值得记）

### pip 官方源卡死
`pip install lodedb[embeddings] onnxruntime-gpu forge-guardrails microagents` 用默认源 9 分钟无进展。
换清华源后逐个装，1.5 分钟全部完成。**以后这台机器 pip 一律带 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。**

### LodeDB 的版本连锁冲突
`lodedb[embeddings]` 把 `transformers` 降到 4.57.6、`huggingface_hub` 降到 0.36.2；
`sentence-transformers` 带的 `datasets` 又要求 hub 有 `BucketNotFoundError`（0.36.2 没有）。
试过把 hub 升到 2.5.0 → transformers 4.57.6 要求 hub <1.0，又崩。

**正解**：hub 回到 0.36.2，保留 transformers 4.57.6，用 `lodedb[torch]` 的 PyTorch 回退路径
（ONNX providers 里已出现 `CUDAExecutionProvider`）。8772 服务全程健康，没有重启。

### onnxruntime-gpu 被安全删除守卫拦
pip 清理临时文件时触发 `[safe-delete][SAFE_DELETE_BULK_GUARD_ERROR]`。
不影响最终结果（torch 回退已足够），但说明这台机器的 pip 安装会被安全策略干扰。

### 预设文件漂移（既有问题，非本次引入）
`test_local_chain S5.4` 判红：出厂 `dgtf_config.yaml` 新增了 `answer_assembly: disabled`，
但 `configs/本地模型-全链路.yaml` 是更早生成的。用设计好的复跑动作重新生成后 43/43 PASS。
**没有改判据来"让它绿"。**

---

## 5. 验证结果

### 混合链路冒烟（S1–S7 全 PASS）
```
mode=legacy  hybrid_ready=True
PASS S1 8772 推理服务          status=ready
PASS S2 8773 shim /v1/models  models=['local']
PASS S3 Forge Proxy 8081 透传  models=['local'] choices=1
PASS S4 LodeDB GPU 嵌入        device=cuda hits=1
PASS S5 microAgents 编排层     version=0.1.0
PASS S6 开关隔离               legacy 零覆盖 / hybrid → 8081
PASS S7 DNT 三态 + L5 隔离     答案逐字不变
```

### SA 稳定接口（5/5 PASS）
```
test_sa_architecture_contract  PASS
test_sa_chat_parity            PASS (32 cases, exact)
test_sa_run_contract           PASS
test_sa_dispatch_policy        PASS
test_sa_engine_takeover        PASS (10 checks)
```

### 本地链路（43/43 PASS）
```
test_local_chain               PASS 43 / FAIL 0（含 8 个变异体全被抓到）
test_openai_shim               TOTAL PASS 36 / FAIL 0
test_max_new_cap               23/23
```

---

## 6. DNT 五原语的软件代理（L5 可选形状）

`dnt_phase.py` 不是张量实现，是**控制面可计算代理**：

| 原语 | 张量实验读数 | 软件代理 |
|---|---|---|
| `&` | 数字级 AUC 0.998（0.5B） | 答案主张 vs 检索证据的支撑度分歧 |
| `0` | a_void 0.734 | 无证据 → `undecided`，不编造 |
| `1` | v1 上 0.471（失效） | 三态 `commit/pending/undecided` |
| `ing` | 首命中 1.0 轮 / 饱和 4.2 轮 | 连续 N 轮无新证据即停 |
| `/` | 3B 许可/禁止各 −70pp | 相位化 system 前缀，默认用许可措辞 |
| `(all)` | attention 权重即 provenance | latent slots 汇聚 + provenance 同源 + 超槽位证据留痕 |

开关 `DNT_SA=1` 才启用；只在 `engine_result.meta` 加 `dnt` 片段，不改 answer/backend/stop_reason。

`broadcast_all()` 的硬约束：`rowsum == 1.0`、`provenance_same_source=True`、超出槽位的证据必须进 `conflicts`（不许静默丢失）。判据 S8 锁死这三条。

### microAgents 编排桥

`micro_agents_bridge.py` 把 SA 现有 `app_tools.TOOLS`（8 个 OpenAI function schema）转成
microAgents `Tool` 并生成统一 schema（7 个具名工具）。**只做 schema 适配和只读快照**，
不碰 SA 的实际 dispatch / LLM 调用。判据 S9 锁死"工具零丢失 + schema 非空"。
microAgents 0.1.0 本身只有 `register_tool` / `get_tools_schema`，没有 `run`——
它是工具注册框架而非完整编排器，SA 的编排仍由 `dgtf_arch` 负责。

---

## 7. 边界与后续推进

**已关闭的第二轮边界**（2026-11-27 晚）：
- ~~microAgents 只是已装、未真正编排~~ → `micro_agents_bridge.py` 已把 8 个 SA 工具转成
  microAgents Tool 并生成 schema，S9 PASS。但 microAgents 0.1.0 无 `run`，编排仍由
  `dgtf_arch` 负责——这是该库本身的边界，不是没做。
- ~~DNT `(all)` 未接入~~ → `broadcast_all()` 已接入，S8 PASS。

**正在推进（工具链安装中）**：
- **Ollama 快通道**：安装包从 gh-proxy 四段并行下载（GitHub 直连被阻断）。
- **21GB Qwen3.6-35B-A3B**：`unsloth/Qwen3.6-35B-A3B-GGUF` 的 UD-Q4_K_M（22.13GB）
  从 ModelScope 八段并行下载中。
- **llama-wackMall-hybrid 编译**：CMake 已装；VS 2022 Build Tools（C++ 工具链）与
  CUDA 12.6 toolkit 安装中。6GB 显存跑 expert offload 的性能尚未验证。

**已跑通（2026-11-28 凌晨，CPU 版）**：
- llama.cpp **b12811 CPU 版**（25MB）加载 Qwen3.6-35B-A3B 成功：
  `model loaded` 52 秒，`qwen35moe` 架构识别正常，8080 提供 OpenAI 兼容接口。
- 推理实测（6 线程 / 4-bit 22GB / 纯 CPU）：**prefill 6.7 tok/s，decode 2.2 tok/s**；
  关 thinking 后「1+1」直接答 `2`。
- hybrid 上游切 `DGTF_HYBRID_UPSTREAM=llama` 后 base_url→8080、model=`qwen3.6-35b-a3b`。

**端到端三层联动（真跑）**：

| 问题 | 检索 | DNT | 模型答案 |
|---|---|---|---|
| 引擎最新版本是多少 | 命中 V2.4.5 | support=1.0 → **commit/hard** | `V2.4.5` |
| 量子隧穿阈值是多少 | 不相关 | support=0.0 → **undecided/soft** | `不知道` |

**修复的真缺陷**：LodeDB 的 `search` 只返回 `(score, id, metadata)`，**不含原文**。
原 `_lodedb_knowledge` 用 `getattr(h,"document")` 永远拿空，导致「检索命中但证据为空」、
DNT 恒为 support=0。改为 `db.get(id)`（须在 `with` 块内）。S4 判据同步加「原文必须非空」。

**仍成立的边界**：
- **CUDA 版仍是生产配置**：370MB 的 `llama-b12811-bin-win-cuda-12.4-x64.zip` 被 gh-proxy
  动态限流（37–230KB/s 波动），后台续传中。CPU 版 2.2 tok/s 只够验证功能与架构。
- **hybrid 是可选开关，不是默认**：默认 legacy，避免打断正在跑的判据与 App。
- **PyTorch 版本被 lodedb 间接改动**：transformers 4.57.6 / hub 0.36.2，已验证 8772 健康与全部 SA 判据 PASS。

---

## 8. 复现

```bash
cd "D:/Meta-DGTF-道生三阶模型"
PY="local_model/envs/dgtf_llm_env/Scripts/python.exe"

# 四通道冒烟
PYTHONUTF8=1 $PY scripts/test_hybrid_chain.py

# SA 稳定接口
for t in test_sa_architecture_contract test_sa_chat_parity test_sa_run_contract \
         test_sa_dispatch_policy test_sa_engine_takeover; do
  PYTHONUTF8=1 $PY scripts/$t.py
done

# 本地链路
PYTHONUTF8=1 $PY dgtf_app/test_local_chain.py
PYTHONUTF8=1 $PY scripts/local_model/test_openai_shim.py

# 切到 hybrid（需先起 Forge）
$PY -m forge.proxy --backend-url http://127.0.0.1:8773/v1 \
  --backend openai --model local --host 127.0.0.1 --port 8081 &
DGTF_LOCAL_CHAIN=hybrid PYTHONUTF8=1 $PY -c \
  "import sys; sys.path.insert(0,'dgtf_app'); import hybrid_chain; print(hybrid_chain.health_snapshot())"
```
