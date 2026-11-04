# 云 ascend 加倍预算仍不 ready（2026-11-05）

- 真云 ascend，route 0,1；
- 预算 900,000（有效阈值 840,000）；
- 实际 847,971 tokens / 110 calls；
- goal：start=0, end=1, reached_end=true；
- traversed=[0,1,both]：状态机在终点外又加入 both；
- views：0/1/both；
- answer_available=true；
- quality=unverified；ready=false；
- 原因：过程合同未过，不是单纯预算不足。

## 结论
- 加倍预算仍不能把 ascend 变 ready；
- 继续加预算不是解法；
- 需要改过程合同/生成质量，不是烧钱。

证据：docs/cloud_ascend_budget_latest.json。
