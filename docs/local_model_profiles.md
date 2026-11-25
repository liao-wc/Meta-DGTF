# 本地推理档位（6GB 卡）· 实测与选型

> 硬件：GTX 1660 Ti **6144 MiB** / TU116（算力 7.5，**无 tensor core**）
> 数据来源：2026-11-25 实机实测（权重用 CPU 侧 `get_memory_footprint()` 量，速度用真实 `generate`）

## 1. 为什么不能"直接上 1.5B"

0.5B fp32 的实测占用是 1884.6 MiB 权重 + **3162 MiB 固定开销**
（CUDA context + graph cache 3072 序列 + 激活 + tokenizer）= 5047 MiB。
这个底盘换模型也得付。

| 方案 | 权重 | +3162 | 合计 | 6144 够吗 |
|---|---|---|---|---|
| Qwen2.5-1.5B **fp32** | 5888.8 | 3162 | **9051** | ❌ 差 2907 |
| Qwen2.5-1.5B **fp16** | 2944.4 | 3162 | **6106** | ⚠️ 只剩 38，graph 一涨就 OOM |
| **R1-Distill-1.5B fp16** | 3389.5 | 3162 | **6552** | ❌ 差 408 |

**结论**：1.5B 想上，必须①降精度 ②或砍 graph cache ③且**不能与 0.5B 共存**。

## 2. 实测三档（同一张卡，同一题面）

| 档位 | 显存 | ms/token | LoRA adapter | 结构化 JSON |
|---|---|---|---|---|
| **0.5B fp32**（生产） | 2815 MiB | **28** | ✅ 4 个全支持 | 弱：元层 3 次调用 141.9s，`engagements=0` |
| **1.5B fp16** | 3076–3946 MiB | **88.9** | ❌ 尺寸不匹配 | **强：真实链路 5.0s 返回合格 JSON** |
| 1.5B int8 | 1702 MiB | 287 | ❌ | 强，但 dequant 拖累，**比 fp16 慢 3.2×** |
| R1-Distill 1.5B fp16 | 3389 MiB | ~100（未精测） | ❌ | 弱：输出 CoT，JSON 不稳定 |

### 两个反直觉的实测结论

**int8 是负优化。** TU116 无 tensor core，`MatMul8bitLt` 的 dequant 开销
吃掉了精度收益：int8 287ms/token vs fp16 88.9ms/token。**别为省显存上 int8**——
省不出速度，反而慢 3 倍。

**1.5B 比 0.5B 更快（端到端）。** 0.5B 单 token 快 3 倍，但它产不出合格 JSON：
元层 3 次调用 141.9 秒、`probes=0`、`engagements=0`，等于白跑。
1.5B 一次 5.0 秒就返回 `{"items":[{"id":"t_001","how":"一句话"}]}`。
**端到端看，1.5B 快 9 倍。**

## 3. 三档定位

| 档 | 用途 | 为什么 |
|---|---|---|
| `0.5b`（默认） | 全部现有链路 | 4 个 LoRA adapter 覆盖 route / self_check / dual_judge 等专用 stage，这些都**在 0.5B 上训过**；换基座即失效 |
| `1.5b` | 需要强结构化输出的重任务（元层决策、契约修复） | 通用 JSON 能力够，实测 5s 出合格结果；但**专用 stage 未验证** |
| `r1` | 仅备选 | 推理模型输出 CoT，JSON 稳定性差于 Instruct；参数还多 15% |

## 4. 切换（含自动回滚）

```bash
python scripts/local_model/switch_model.py --status
python scripts/local_model/switch_model.py --to 1.5b    # 强结构化模式
python scripts/local_model/switch_model.py --to 0.5b    # 恢复生产
```

实测：0.5b→1.5b **30.4s**，1.5b→0.5b **28.8s**，adapter 均正确恢复。

## 5. 稳定性的三个支柱

1. **按端口找 PID**（`netstat -ano`），不 kill 全量 python；停完**轮询端口释放**而不是 sleep 固定值。
2. **轮询 `/health` 到 ready 才算成功**，超时 180s；`status=error` 立刻判失败。
3. **失败自动回滚**到 `0.5b`（生产配置），绝不留空窗。`--no-rollback` 可关。

服务侧另有两道兜底（2026-11-25 补）：
- **adapter 加载失败降级**：原来第一个 adapter 走 `PeftModel.from_pretrained` 没有
  try/except，0.5B 的 LoRA 挂到 1.5B 上必抛 size mismatch（hidden 4864 vs 8960），
  直接把整个服务打成 `error`。现在降级为「无 adapter 继续服务」，失败明细进
  `self.adapter_errors`。
- **graph 路径 fallback**：`generate_graph` 失败自动回落慢路径，不会整请求失败。

## 6. 风险

- **换 1.5B 会丢 4 个 LoRA adapter**。通用能力仍在（实测 JSON 合格），但
  `route` / `self_check` / `dual_judge` 这些 stage 的实际表现**没有验证过**。
  所以生产默认保持 0.5B，1.5B 只在需要强结构化输出时临时切。
- **两档不能共存**：2815 + 3076 > 6144。切换期间 8772 约有 30 秒不可用。
- **R1-Distill 不推荐**：参数 1.777B（比 Qwen1.5B 多 15%），fp16 权重 3389 MiB
  更紧；且它是推理模型，输出长思维链，对「严格 JSON」这种任务反而更差。

## 7. 换 1.5B 能不能救元层的 crystallize？—— 实测答案：不能，且原因不在模型

2026-11-25 用 1.5B 实跑元层深验（回放 0/1/both + 真跑元层），结果：

| | 0.5B | 1.5B |
|---|---|---|
| `probe_meta` 耗时 | **141.9 s** | **15.7 s**（快 9 倍）|
| `probe_meta` tokens | 6153 | 6155 |
| `probes` / `engagements` / `suspensions` | 0 / 0 / 0 | **0 / 0 / 0** |
| `meta_closure.total` | 5 | 5（数据链是通的）|
| `crystallize` | 0.5 | **0.5** |

**耗时差 9 倍、产出完全相同** —— 这一条就排除了「模型不够强」：
如果真是能力不足，1.5B 至少该多一点产出。

### 真因一：`probe_meta` 的 token cap 只有 224

`gates.DEFAULT_MAX_NEW["probe_meta"] = 224`，而 cap 是 `min(请求, 表值)`。
元层要输出的 JSON 含 probes + engagements + suspensions + reconfirmations +
revocations，5–8 条张力就要 600+ token ⇒ **224 下每跑必截断**，
`parse_json` 拿到残片返回 `{}`，于是三项全空。

这与 `answer_assembly` 那个 64 token 截断是同一类缺陷（新 stage 没登记够长度）。

已修：**224 → 640**。为什么不给 1024——实测 1024 反而把整跑拖到超时
（1500 s 无产物），因为元层 prompt 带 5 条张力时模型会**写成长段自然语言而非 JSON**，
引擎日志原话：「无新元决策（没裁决、没决定不消解、没探针）」「疑似 LLM 偷懒」。

### 真因二（V2.4.3 已修）：元层 prompt 对本地小模型过重

system 里叠了「probes / engagements / suspensions / reconfirmations / revocations」
五类字段 + 编号规则（t_ 与 s_ 两套不许互换）+ 至少碰一个的硬约束，
user 里又叠了 residue / 5 条张力 / 层内悬置 / 已有探针 / 可碰的点。

本地 0.5B–1.5B 会被淹没：要么输出自然语言，要么只吐前几个字段。

**修法不是换更大的模型，是拆步骤** —— V2.4.3 加了「补刀」：主调用完全零产出时，
再发一次**只问决策**的调用，schema 只有一个字段、每条张力二选一。

| 指标 | 修前 | 修后 |
|---|---|---|
| `crystallize` | 0.5 | **0.75** |
| `suspensions` | 0 | **1** |
| 墙钟 | 899–1392 s | **305 s** |

还剩 `engagements=0`：补刀那条被模型判为 `suspend`（对这几条张力是诚实结论）。

### V2.4.4 / V2.4.5 已把这三个口子收掉

- V2.4.4：补刀只在末圈触发；空 `text` 带编号重问一次，仍空则丢弃留痕；
  补刀 prompt 恢复「判缺判据也算裁决」⇒ `engagements` **0 → 1**。
- V2.4.5：`text` 原样复述 `target` 视同未交代，进重问。

`crystallize` 仍为 **0.75**：唯一张力被判可裁决，`suspensions=0` 是合法
结论，不为刷指标强制产出两类。

## 8. V2.4.5 的 1.5B 对照：指标不变，但理由质量变了

2026-11-25 在 1.5B 上跑同一带张力深验（V2.4.5，10/10 PASS）：

| | 0.5B fp32（4 adapter） | 1.5B fp16（无 adapter） |
|---|---|---|
| 墙钟 | **84.2 s** | **837.0 s**（约 10 倍） |
| LLM 调用 | 48 | 41 |
| `crystallize` | 0.75 | **0.75**（不变） |
| `engagements` / `suspensions` | 1 / 0 | 1 / 0（不变） |
| `engagements[0].how` | 「如何确定当前缺判据、无法裁定？」 | 「读数格的责任人归属应根据创建时间确定，以避免重复记录。」 |

**结论**：换 1.5B **救不了 `crystallize`**（四件事的缺口是「全裁或全悬」
的合法结论，不是模型能力）；但**确实救了理由质量**——0.5B 给的是把
prompt 措辞改写成问句，1.5B 给的是具体判据（创建时间）+ 理由（避免重复）。

代价是 10 倍耗时与 4 个 LoRA adapter 全丢。定位：

- 日常 / 门禁 / 生产：**0.5B**（84 s 出结果，自检/双裁判/路由齐全）
- 需要审计元层理由的实质内容：临时切 1.5B 跑单次深验，跑完切回

上次 1.5B 深验 900 s 超时、这次 837 s 完成，差别来自 V2.4.4 的末圈补刀
省掉了重复调用；即便如此余量只有 63 s，**不能当作稳定验证档**。

## 9. 1.5B 完整验收实测（2026-11-25）与最优方案

在 1.5B 上跑了完整 `scripts/final_acceptance.py`（52 步，33 m 17 s）：

| | 0.5B（生产） | 1.5B |
|---|---|---|
| 墙钟 | 18 m 58 s | **33 m 17 s** |
| 结果 | **51 PASS / 1 SKIP / 0 FAIL** | 49 PASS / 1 SKIP / **2 FAIL** |
| `fused_full_chain` | 167.5 s | 550.0 s |
| `e2e_app_local` | 486.4 s | **901.9 s 超时** |

两项失败都在预期内，且与模型能力无关：

- `graph_decode` G7「LoRA stage 用专属 graph（adapter::dual_judge）」判红，
  实测落 `base`。1.5B 底座 hidden size 8960 与 0.5B LoRA 的 4864 不匹配，
  adapter 全丢是事实，**base graph 是正确降级**，不是代码缺陷。
- `e2e_app_local` 901.9 s 超时（脚本内部 900 s 上限），0.5B 同项 486.4 s。
  纯速度差异。

### 最优方案：分层用，不把 1.5B 当通用档

1. **生产 / 门禁 / 完整验收一律 0.5B fp32 + 4 adapter**。
   这是唯一能拿到 51/1/0 且保留 self_check / dual_judge / route 的档位。
2. **1.5B 只做「元层理由质量审计」**：单次带张力深验，拿实质理由，
   不跑 e2e / graph 类步骤。
   ```bash
   python scripts/local_model/switch_model.py --to 1.5b
   python scripts/local_model/probe_meta_replay.py --deep --timeout 1200
   python scripts/local_model/switch_model.py --to 0.5b
   ```
   `--timeout` 建议 1200 而非 900：实测 837 s，余量仅 63 s，容易波动超时。
3. **跑完必须切回并恢复证据**：1.5B 跑次会覆盖
   `docs/acceptance_latest.json` 等证据文件，本次已在跑前备份、跑后
   `git restore docs/` 恢复，生产基线仍是 51/1/0（19:09:18）。
4. **若一定要在 1.5B 上跑完整验收**，需先解决两件事：把 e2e 内部 900 s
   上限放宽到 1800 s 以上；并把 `graph_decode` G7 改成「无 adapter 时
   base graph 合法」的口径（与 SA 调度判据同样的「锁规则不锁具体值」修法）。
   这两项属于判据语义变更，未在本次执行。

**结论**：1.5B 是「理由质量专用深验档」，不是「更强的生产档」。它提升的是
元层交代的实质内容，代价是 10 倍深验时长、3 倍完整验收时长和全部 4 个
LoRA adapter；用对场景才有收益。
