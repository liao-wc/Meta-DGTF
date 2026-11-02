# App V2.1.22 发布说明（2026-11-03）

> 类型：PATCH（撤销 dual_judge=auto 默认，恢复 llm；数据修正）。引擎 V2.2.124 不变。

## 1. 追加样本后的修正

热岛题 serial cloud：

| 形态 | caps | ready | 中位 | 墙钟 |
|---|---|---|---|---|
| dual_judge=auto（5 样本） | .8806/.9274/.3894/.3607/.3897 | 2/5 | .3894 | 620–700s |
| llm/llm（5 样本） | .900/.8975/.3968/.9056/.8779 | 4/5 | .8975 | 615–730s |

- 同期对照：dual auto .3607/.3897 vs llm/llm **.8779 / ready=true**；
- 早期 dual auto 两样本高估；质量第一 ⇒ 撤销 App 2.1.19 默认 auto，恢复 `dual_judge_mode: llm`；
- self_check 保持 llm；深链路 serial 不变。

## 2. 验证

- App selftest 477/0；fast_gate / 一键验收见最新证据。
