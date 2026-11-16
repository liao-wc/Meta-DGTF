# App V2.11.273 发布说明

日期：2026-11-16
主题：修 `test_route_kernel` 两条 false-red 判据

## 为什么

`run_route_kernel` 后来新增了前置执行器选择：`ProductionPolicy` /
`AdvancedPolicy` / `agent_loop` / `AnswerPolicy`。两条老判据仍然只给
`StatePolicy.run` 和 `FixedPolicy.run` 打桩，调用在到达被测对象之前就被
`AnswerPolicy` 接走：

- `test_fixed_is_state_driven_subroute` 期望 `subroute=fixed`，实际 `policy=answer`；
- `test_state_falls_back_to_fixed` 期望 `policy=fixed`，实际走 `['answer','local']`。

先分清类型：实现里 `_fixed_subroute_reason()` 与 `state→fixed` 的回退代码逐行都在，
关掉前置分支后两条判据立刻过 —— 这是**判据过时**，不是能力回归。

## 修法

不是放宽断言，而是**隔离被测路径**：

```python
STATE_ROUTE_ONLY = dict(
    answer_llm=False, advanced_auto=False, autonomy_enabled=False,
    production_engine=False, all_on_profile=False,
)
```

两条老判据加 `**STATE_ROUTE_ONLY`，继续用原来一字不改的断言检查子路由与回退。

同时补一条新判据 `test_answer_policy_preempts_state_when_enabled`，把新行为登记下来：
`answer_llm=True` 时 `AnswerPolicy` 必须被调用、其结果必须成为最终快照。
否则两条老判据被隔离后就没人证明前置路由还在工作 —— 那是把"查过了"的错觉当成覆盖。

## 判据

- `test_route_kernel` 4/4；
- SA 套件 173/173（此前 170/172，两条 false-red 归零）；
- **变异体 3/3 被杀**：去掉任一条隔离 → 对应老判据红；把新判据的 `answer_llm=True`
  改 False → 新判据红；
- `fast_gate` 32/0。

## 边界

- 这两条判据现在测的是"隔离后的 state 子路由/回退机制"，**不覆盖**前置执行器选择本身；
  前置选择由新判据单点覆盖，生产路径的端到端行为仍由仿真台矩阵负责。
