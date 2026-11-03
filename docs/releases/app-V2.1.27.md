# App V2.1.27 发布说明（2026-11-03）

> 类型：PATCH（quality 档默认 self_check=llm）。引擎 V2.2.124 不变。

## 1. 真实样本：self_check 是 quality 档质量关键杠杆

热岛题 serial cloud：

| 形态 | cap | ready | 墙钟 | tokens |
|---|---|---|---|---|
| quality self_check=llm | **0.9060** | **true** | 650.1s | 434,776 |
| quality self_check=auto（3 样本） | .3894/.3607/.3897 | false | 620–700s | 413–422k |

- auto 节省少量墙钟但答案不可交付；llm 自省 cap .906/ready；
- quality 档强制 `ds.self_check_mode=llm`（fast/低预算档保持 auto）；
- 仅在 plan 内覆盖并留痕，不改写预设/全局配置。

## 2. 验证

- 实跑 plan：quality 题 scm=llm；余额低 tier=fast 时 scm=auto；
- App selftest 477/0；fast_gate / 一键验收见最新证据。
