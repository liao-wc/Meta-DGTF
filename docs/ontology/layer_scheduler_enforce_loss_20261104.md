# Enforce-loss 零成本审计（2026-11-04）

> 用 shadow 真跑产物模拟“若强制跳过 both/all 会丢什么”。
> 不是质量 A/B；sim quality 不可测。

## 结果

- 真实 shadow pack：route 0,1,both,all；planned skips = both,all；
- 模拟 enforce route：0,1；
- 两层实际/模拟 fidelity 都 1.0，无 hard failure；
- 但结构损失：
  - both threads = 2；
  - both duel_suspensions = 3；
  - all decision = true；
  - all actions/not_do/residual 均为 0；
- 证据：docs/layer_scheduler_enforce_loss_latest.json。

## 结论

- enforce 不是“零代价省层”：会丢张力/对撞与 all 决策字段；
- fidelity 1.0 不能证明质量不变（sim quality 未测）；
- 因此 **C58（enforce 安全/质量中性）refuted**；
- 在规则能保留张力/决策前，不默认 enforce。
