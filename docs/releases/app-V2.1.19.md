# App V2.1.19 发布说明（2026-11-03）

> 类型：PATCH（默认 dual_judge_mode=auto）。引擎 V2.2.124 不变。

## 1. 双判默认 auto（确定性优先，LLM 按需）

热岛题真实 App，serial cloud，`self_check=llm`：

| 形态 | cap | tokens | 墙钟 | ready |
|---|---|---|---|---|
| dual_judge=llm 历史 4 样本 | .900/.8975/.3968/.9056 | 382–424k | 640–730s | 3/4 |
| dual_judge=auto 2 样本 | **.8806/.9274** | 415k | **625/670s** | **2/2** |

- dual auto 质量不低于历史中位、ready 2/2、墙钟略低；
- 采用 `configs/道生专属模式.yaml` 的 `output.dual_judge_mode: auto` 作为默认；
- self_check_mode 保持 llm；本地链/引擎主配置不受影响。

## 2. 验证

- App selftest 476/0；fast_gate / 一键验收见最新证据。
