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
