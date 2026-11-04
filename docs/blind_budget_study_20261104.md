# BL-03 预算/努力对照（2026-11-04，关键单样本）

> 问题：请综合安全、速度与成本，给出最终部署决策，并列出残余风险与未解决项。

| 方案 | 墙钟 | tokens | ready | quality | 停止原因 |
|---|---|---|---|---|---|
| 默认（cloud serial，effort auto，rounds auto） | 625.1s | — | false | verified | 体力耗尽（预算截断） |
| effort=high + thinking=on | 990.1s | 613,271 | false | verified | 体力耗尽（预算截断） |
| rounds=2 | 1120.1s | 984,115 | false | verified | 体力耗尽（预算截断） |

结论：
- 加 effort/thinking 或加圈数都没有把 BL-03 变成 ready，只增加墙钟与 tokens；
- 「预算截断」不是 token/effort 不足，而是停止语义/readiness 判据的问题；
- 默认 cloud auto 保持不变；后续应改收敛/readiness 判定，而不是暴力加预算；
- 证据：docs/blind_cloud_one_result.json、blind_cloud_effort_high_20261104.json、blind_cloud_rounds2_20261104.json。

## 扩展审计：verified 但截断

- 扫描全部历史/归档产物：**37 份**产物满足 answer_quality=verified 且 answer_ready=false，且停因含体力耗尽/预算/截断；
- 证据：docs/truncation_audit_latest.json；
- 说明「verified 不代表 ready」是系统性口径问题，不是 BL-03 孤例；
- 新增 C18（verified ⇒ ready）状态 refuted。

### I6 回放（历史审计）

- 对 37 份截断产物跑 I6：**26/37 FAIL**（verified 未 ready 且原因为空）；
- 这些是历史产物，**不静默补写/不篡改**；只作为“I6 有牙齿”的证据；
- 最近 30 份产物 I6 全 PASS（新产物已带原因）；
- 证据：docs/truncation_audit_latest.json。
## 复核：rounds=2 仍未 ready（逐层）

- 默认/effort high：0/1/both 各 1 圈即截断，all 2 圈截断；
- rounds=2：
  - 0 层自然达成；
  - 1/both 层“连续 2 圈点名同一批问题未消化（层内空转）”；
  - all 层 3 圈仍被截断；
  - answer_ready 仍 false。
- 结论：加圈数只把截断从 0/1/both 推后，all 仍不自然停；**readiness 要求所有进入层自然停**，所以加预算/圈数仍无效。
- 新增 C22：rounds=2 可让 BL-03 ready → refuted。
