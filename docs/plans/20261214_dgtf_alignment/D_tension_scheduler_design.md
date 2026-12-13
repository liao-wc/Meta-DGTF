# D · 张力接回 Scheduler 设计草案

- 日期：2026-12-14
- 性质：只读审计 + 新增设计；**未修改任何调度/引擎代码**
- 前置：`A_concept_alignment.md`、`B_api_contract.md`
- 一句话：张力现在**已经影响路由**（布尔），但不影响**圈数/温度/停止**。本草案把“布尔开关”升级为“可计算强度 T”，并给出阈值、动作表、接入点与回退方案。

## 1. 现状：张力到底接到了哪

| 位置 | 代码 | 行为 | 局限 |
|---|---|---|---|
| 题面关键词 | `layer_state_machine.py:180-182` `_tension_hint()` | 题面含“冲突/矛盾/张力/对立/二选一/是否必须” ⇒ 允许进 both | 只影响“是否跳过”，不区分强度 |
| 状态置位 | `:249-250` | `threads_both>0 or amps0>0` ⇒ `tension_seen=True` | 布尔；一旦置位，后续不再区分高低 |
| 跳过判定 | `:195-200` `_skip_reason()` | 无张力 + 非决策题 ⇒ 跳过 both/all | 同上 |
| 增层 | `:253-256` | `tension_seen` ⇒ 把 both 加进 route | 同上 |
| 回跳 | `:302-306` `auto_layer_reentry()` | `threads_both==0` 且有张力 ⇒ 回跳 both 补张力 | 只看“有没有”，不看“够不够” |
| 选层 | `:507-509` `auto_request()` | both 候选取 `tension_seen` | 权重固定 5，不随强度变 |
| 产物 | 引擎 `:25995-26002` | `argument_graph` 落 `defeated/undecided` | 只进报告，不进调度评分 |

**结论**：`&` 不是“只留痕”，但也**没有真正驱动生成节奏**。它驱动的是“去不去 both”，而不是“多跑几圈、升温、晚点停”。

## 2. 两套调度器的现实（必须先说清）

| 调度器 | 文件 | 谁在用 | 含 EVOI/MPC/Pareto |
|---|---|---|---|
| `LayerScheduler` | `layer_state_machine.py` | **生产引擎**（引擎 `:21957` 创建；`:29584-29614` 在续跑路径重建并恢复 jump_stack） | 否（只有 entry policy / skip / add / reentry / jump） |
| `Scheduler` | `scheduler.py` | 参考实现：`orchestrator.py:15`、`shadow.py:19`、`tests.py:17`；以及 SA 的 `dgtf_engine/sa/native/runtime.py:22` | 是（`_score/_mpc/plan`） |

**因此**：
- 张力接回“生产调度”的落点是 `LayerScheduler`，不是 `scheduler.py`；
- 若要让张力影响 EVOI/MPC，需要同时改参考实现或 SA runtime，但那是第二阶段，且不能声称“生产已用 EVOI”。

## 3. 张力强度 T 的定义

### 3.1 信号源（全部来自现有产物，不新增 LLM 调用）

| 代号 | 信号 | 来源（字段/函数） | 归一化 |
|---|---|---|---|
| `c` | 未决冲突量 | `argument_graph.defeated + undecided`（引擎 `:25995`）或 `both` 视图 `adjudications + threads` | `min(1, (d+u)/6)` |
| `w` | 张力线条数 | `state["threads_both"]`（`:233`） | `min(1, w/5)` |
| `u` | 悬置量 | `state["unknown_n"]`（`:228`） | `min(1, u/8)` |
| `b` | 债务量 | 1 层 `deferrals[status=deferred]` 的 sub_id 数（引擎 `:34524-34528`） | `min(1, b/5)` |
| `e` | 证据缺口 | `answer_quality == "needs_evidence"`（`claim_gap.py:76`） | 1 / 0 |
| `s` | 语义停滞 | 本圈新增 `new_amps + new_threads`（`view.round_log`） | `clamp(1 - (new)/3, 0, 1)` |

> 为什么用“计数饱和”而不是“比例”：当前 `argument_graph` 只有 defeated/undecided，没有 accepted 总数；用比例会恒等于 1（分母=分子）。计数饱和是诚实的近似，且可解释。

### 3.2 合成

```text
T = clip( 0.30*c + 0.15*w + 0.15*u + 0.15*b + 0.10*e + 0.15*s , 0, 1 )
```

- 权重放在 `config.scheduler.tension.weights`，默认如上；
- 缺信号的项按 0 计，并在 `tension_inputs` 里标注 `missing`（不猜）；
- `T` 只在 `after_layer` 之后更新，**不读答案文本**。

### 3.3 阈值与滞回

| 档 | 进入条件 | 退出条件 | 目的 |
|---|---|---|---|
| 高 | `T ≥ 0.66` | `T < 0.58` | 避免 0.65/0.67 抖动 |
| 中 | `0.33 ≤ T < 0.66` | — | 保持现状 |
| 低 | `T < 0.33` | `T > 0.41` | 低张力允许收敛 |

滞回宽度 0.08，可配 `config.scheduler.tension.hysteresis`。

## 4. 调度动作表

| 动作 | 高张力 | 中张力 | 低张力 |
|---|---|---|---|
| `rounds` | **+1 圈**（每层最多 +2；`rounds_locked` 时不动） | 不变 | 不变（可 -1 若已超基线） |
| `route` | 缺 both ⇒ **加 both**；缺 all 且是决策题 ⇒ 请求 all | 维持 | 无张力且非决策题 ⇒ 跳过 both/all（现状） |
| `temperature` | 0/both 的生成 **+0.10**（上限 0.85） | 基线（默认 0.6） | 基线；fact 题恒 0 |
| 融合 | both 必须跑；`synthesis` 缺失 ⇒ 不允许进 all | 现状 | 允许跳过 |
| 停止 | `min_gain` 0.10 → **0.05**；`can_stop` 暂缓到 both 完成 | 0.10 | 0.10（可提前停） |
| 重入 | 允许 1 次回跳 both（现状 `reentry_left`） | 0 | 0 |
| 预算 | **预算优先**：`max_tokens/max_minutes` 触顶时，动作降级为“只记录不执行” | 同 | 同 |

### 4.1 温度的安全边界

- 只对 `0` 与 `both` 的生成生效；`1`（事实/三态答案）与 `all`（闭合）**不加温**。
- `qtype == "fact"` 时恒为基线（避免事实漂移）。
- 温度上调必须写进 `packed.layer_scheduler.tension.actions`，可回放。

## 5. 接入点（生产路径）

| # | 位置 | 改动 | 风险 |
|---|---|---|---|
| D-1 | `layer_state_machine.py:143-150` `self.state` | 新增 `tension_score`、`tension_band`（默认 0.0/"low"） | 极低；`snapshot()` 自动带出 |
| D-2 | `:223-250` `after_layer()` | 用 `view` 计算 T 并写 state；保留 `tension_seen` 兼容 | 低 |
| D-3 | `:184-201` `_skip_reason()` | `tension_seen` → `tension_band != "low"`（开关控制） | 中；会影响省层 |
| D-4 | `:253-256` 增层 | 高张力才加 both（中张力仍按 `tension_seen`） | 中 |
| D-5 | `:499-521` `auto_request()` | both/all 候选权重乘 `(1+T)` | 低 |
| D-6 | 引擎 `:21042-21059` `dynamic_adjust` | 接收 `tension_extra`，在 `rounds_locked=False` 时加圈 | 中；动圈数=动成本 |
| D-7 | 引擎 `:10951-10965` `LLM.call` | 增加 `temperature_for(stage, T)`；仅 0/both | 中；动生成 |
| D-8 | 引擎 `:21763-21764`、`:23581-23582` `decide_from_round_log` | `min_gain` 由 T 决定（0.10/0.05） | 低 |
| D-9 | `packed.layer_scheduler` | 自动新增 `tension` 段（state 已序列化） | 无 |

**开关**：`config.scheduler.tension_v1`（默认 `false`）。为 `false` 时所有行为与现在逐字节一致。

### 5.1 最小补丁草图（不应用）

```python
# layer_state_machine.py · after_layer() 末尾（示意）
if bool(getattr(self, "tension_v1", False)):
    t = compute_tension(self.state, v)          # 纯函数，见 §3
    self.state["tension_score"] = round(t, 4)
    self.state["tension_band"] = band(t, self.state.get("tension_band", "low"))
    self.trace.append({"layer": entry, "action": "tension",
                       "score": round(t, 4), "band": self.state["tension_band"]})
```

```python
# 纯函数，放 layer_state_machine.py 顶部或新模块 tension.py
def compute_tension(state: dict, view: dict, weights=None) -> float:
    d = len((view.get("argument_graph") or {}).get("defeated") or [])
    u = len((view.get("argument_graph") or {}).get("undecided") or [])
    c = min(1.0, (d + u) / 6.0)
    w = min(1.0, int(state.get("threads_both") or 0) / 5.0)
    su = min(1.0, int(state.get("unknown_n") or 0) / 8.0)
    b = min(1.0, int(view.get("debt_count") or 0) / 5.0)
    e = 1.0 if str(view.get("answer_quality") or "") == "needs_evidence" else 0.0
    new = int((view.get("round_log") or [{}])[-1].get("new_amps") or 0) \
        + int((view.get("round_log") or [{}])[-1].get("new_threads") or 0)
    st = max(0.0, min(1.0, 1.0 - new / 3.0))
    W = weights or {"c": .30, "w": .15, "u": .15, "b": .15, "e": .10, "s": .15}
    return max(0.0, min(1.0, c*W["c"] + w*W["w"] + su*W["u"] + b*W["b"]
                        + e*W["e"] + st*W["s"]))
```

> 草图仅示意；真实实现需处理 `view` 是对象/字典两种形态（现有 `_view_dict()` 已做）。

## 6. 与 EVOI/MPC/Pareto 的关系

- **生产**：不涉及（`LayerScheduler` 没有这些）。
- **参考/SA**：`scheduler.py` 的 `_p_change()`（`:160`）天然适合吃 `T`——`P(decision changes|a)` 可乘 `(1+T)`；`_score()`（`:180`）的成本项不变。
- 本草案**不**改 `scheduler.py`，只在 `D_summary.md` 标为第二阶段。

## 7. 验收指标

| 指标 | 通过线 |
|---|---|
| 高张力题拿到 ≥1 次加圈/加层 | 3/3 case |
| 低张力题成本不升 | 基线 ±10% |
| `ContractViolation` | 0 |
| `all` 闭合完整度 | 不低于基线 |
| 同输入同 T/同动作 | 确定性（`temp=0`） |
| 开关关闭时产物 | 与现在逐字节一致（时间戳除外） |

## 8. 红线

1. 张力只进调度与守卫阈值，**不改答案文本**（README 红线 9）。
2. 张力不得绕过 `answer_gates` / 事实门。
3. 张力不得突破 token/墙钟预算。
4. 悬置不打分；`T` 里的 `u` 只作强度，不作质量评价。
5. 失败留痕：`tension` 计算失败 ⇒ 记 `tension_error`，按 0 处理，不阻断主流程。
