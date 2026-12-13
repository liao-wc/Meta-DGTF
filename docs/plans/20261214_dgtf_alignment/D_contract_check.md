# D · 红线与契约核对

- 日期：2026-12-14
- 对象：`README.md:347-358` 的 10 条红线 + F2–F5 契约
- 结论：本设计**不新增越权**；唯一的契约变更是 `both` 层可多一个 `tension.score`（需 owner 决策），且它只进调度，不进答案。

## 1. 十条红线逐条核对

| # | 红线（README） | 本设计是否触碰 | 核对结论 | 保障 |
|---|---|---|---|---|
| 1 | 输入是形状，不是数据 | 否 | T 只读结构化计数，不读原文内容 | `compute_tension` 入参是 dict/计数 |
| 2 | 悬置不打分 | **需注意** | T 里 `u = unknown_n/8` 是**强度**，不是对悬置质量打分 | 文档明确：`u` 只表示“未决压力”，不评价悬置好坏；不写任何 suspension 分数 |
| 3 | 未对齐是合法状态 | 否 | T 高不会强制消解；只加圈/加层 | `defeated/undecided` 原样保留 |
| 4 | 停止与清算分开 | **需注意** | T 只改 `can_stop`/`min_gain`，不改清算 | 清算逻辑（settlement）不读 T；停止与否不影响清算执行 |
| 5 | 失败留痕，不删行 | 是（正面） | T 计算失败记 `tension_error`，attempt 保留 | 回滚协议 §3.5 |
| 6 | 入池前挡重复 | 否 | T 不写池；重试走幂等键 | `run_id+stage+round+attempt` |
| 7 | 参数按层可覆盖 | 需支持 | 权重/阈值可按层覆盖 | `config.scheduler.tension.by_layer` |
| 8 | 自省是另一个视角，不可合并 | 需注意 | T 不读 self 通道文本；只读数值/计数 | 若未来用 self 信号，只取数值先验 |
| 9 | EML 只动调度与守卫阈值，不碰答案 | **核心约束** | T 是调度信号；不进答案、不改 `answer_quality` | 不写 answer/citation；`scheduler_priors()` 仍只出数值 |
| 10 | 没有读数就不假装有 | 是（正面） | T 的每个分量都写 `tension_inputs`；缺项标 `missing` | 不把缺失当 0 静默处理（0 是“无信号”，missing 是“没读到”） |

## 2. F2–F5 契约核对

| 契约 | 本设计的关系 | 是否越权 |
|---|---|---|
| **F2 all ClosurePackage** | T 不写 `decision/actions/not_do/residual_risks/provenance/confidence`；只影响 all 是否被请求 | 否 |
| **F3 1 AnswerSet** | T 不碰 `answer_set/coverage/citations`；只影响 1 是否加圈 | 否 |
| **F4 both 论证契约** | T 读 `defeated/undecided`；建议新增 `score`（可选字段） | **可能**：需 owner 决定 `score` 是否进 `layers_both` 的正式输出 |
| **F5 0 生成+审计** | T 读 `aspects/suspensions/round_log`；不生成方面 | 否 |

### 2.1 `tension.score` 的定位（待决策 DD1）

- **方案 A（推荐）**：只放在 `packed.layer_scheduler.tension.score`，不进 `both` 视图 → 零契约变更。
- **方案 B**：进 `layers_both.BothArgumentPackage` 的 `to_dict()` → 需同步 `contracts.py` 文档与测试。
- 无论 A/B，`score` 都不得参与答案文本生成。

## 3. 与 `contracts.py` 硬闸的一致性

| 硬闸（`contracts.py`） | T 的影响 |
|---|---|
| 0 层空 `aspect_map` ⇒ 拒绝（`:188-192`） | 无（T 只读） |
| 1 层 decidable 无 citation ⇒ 拒绝（`:197-199`） | 无 |
| both 缺 `defeated/undecided` ⇒ 拒绝（`:205-207`） | 无（T 读它们，不写） |
| all 动作缺四件套 ⇒ 拒绝（`:214-217`） | 无 |
| all 缺 `not_do/residual_risks/provenance` ⇒ 拒绝（`:218-223`） | 无 |

## 4. 必须保持的四个“不”

1. **不改答案**：T 不得写 `answer`/`citations`/`answer_quality`。
2. **不删败方**：T 高也不许把 `defeated` 清空。
3. **不绕门**：T 不参与 `answer_gates`/事实门的判定。
4. **不破预算**：T 的动作必须先过 `Budget.can()`（`contracts.py:117`）与安全盾。

## 5. 审计留痕建议

`packed.layer_scheduler` 新增（仅开关开启时）：

```json
"tension": {
  "score": 0.62,
  "band": "high",
  "inputs": {"c": 0.5, "w": 0.6, "u": 0.25, "b": 0.2,
             "e": 1.0, "s": 1.0, "missing": []},
  "actions": [{"action": "rounds_extra", "n": 1, "why": "T>=0.66"},
              {"action": "temperature", "stage": "both", "from": 0.6, "to": 0.7}],
  "hysteresis": 0.08
}
```

这样“为什么多跑了一圈/为什么升温”可回放，符合红线 10。

## 6. 结论

- 10 条红线：**7 条无触碰、3 条需注意（2 悬置、4 停止/清算、8 自省）且已有保障**。
- F2–F5：唯一潜在变更是 `tension.score` 是否进 F4；默认方案 A 可做到**零契约变更**。
- 本设计没有把张力做成“只记录不决策”，也没有为了张力破坏答案门/事实门。
