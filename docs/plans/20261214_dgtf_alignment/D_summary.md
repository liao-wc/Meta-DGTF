# D · 汇总

- 日期：2026-12-14
- 状态：完成（设计 + 用例草案；未修改生产代码）

## 1. 产出

| 文件 | 内容 |
|---|---|
| `D_tension_scheduler_design.md` | 现状、两套调度器、T 的定义/阈值/动作表、9 个接入点、补丁草图、验收指标 |
| `D_rollback_protocol.md` | 现状证据、粒度、状态机、幂等、窗口、三条硬约束、与 `resume_ckpt` 的关系、token 级缺口 |
| `D_test_cases.md` | 6 组 22 条用例（T/调度/温度停止/回滚/红线/确定性）+ 落点 + 验收门槛 |
| `D_contract_check.md` | 10 条红线逐条核对 + F2–F5 核对 + 4 个“不” + 审计留痕 schema |
| `D_summary.md` | 本文件 |

## 2. 关键结论

1. **张力不是“只留痕”**：它已经通过 `tension_seen` 影响跳过/加层/回跳/选层（`layer_state_machine.py:195-200/253-256/302-306/507-509`）。
2. **但它没有驱动生成节奏**：不加圈、不升温、不改停止阈值；这是要补的缺口。
3. **生产调度器是 `LayerScheduler`，不是 EVOI/MPC/Pareto 那个 `Scheduler`**：后者只在 `orchestrator/shadow/tests` 与 SA native 用到；不能声称“生产已用 EVOI”。
4. **`...` 只能是层级回滚**：`live_checkpoint` 默认开、`resume_ckpt` 可续跑，但没有 token/KV 快照；强行做 token 级会撞“温度 0.6 不可复现”与答案门。
5. **`tension.score` 能零契约变更落地**：只进 `layer_scheduler.tension`，不进 `both` 视图、不进答案。

## 3. 建议的最小落地顺序

| 步 | 动作 | 影响面 | 验证 |
|---|---|---|---|
| D1 | 纯函数 `compute_tension` + 单测（T1–T4） | 新增函数 | 4 条用例 |
| D2 | `LayerScheduler.state` 增加 `tension_score/band`，只记录不动作 | 1 处 | 快照可见，行为不变 |
| D3 | 动作表接 `skip/add/reentry`（开关 `tension_v1`） | 3 处 | S1–S6 |
| D4 | 接 `dynamic_adjust` 的 `rounds_extra` 与 `min_gain` | 2 处 | H1–H6 + 成本 A/B |
| D5 | 接温度（只 0/both） | 1 处 | H1–H4 |
| D6 | 回滚/续跑判据 | 新增测试 | R1–R5 |

每步都必须满足：`tension_v1=false` 时产物与今天逐字节一致。

## 4. 待决策项

| 编号 | 事项 | 选项 | 建议 |
|---|---|---|---|
| DD1 | `tension.score` 是否进 F4 正式契约 | A 只进 packed 调度段 / B 进 `BothArgumentPackage` | A（零契约变更） |
| DD2 | 温度上调的适用范围 | A 只 0/both / B 四层都可 | A（事实层必须稳） |
| DD3 | 高张力加圈上限 | A 每层 +1 / B 每层 +2 | A 起步，看 A/B |
| DD4 | 是否也改参考 `scheduler.py`（EVOI/MPC） | A 暂不改 / B 同步改 | A；生产不走它 |
| DD5 | 是否做 token 级回滚 | A 不做 / B 做 | A（成本/收益不成立） |

## 5. 证据命令

```text
rg -n "tension_seen|_tension_hint|threads_both|unknown_n" dgtf_engine/dgtf_v2/layer_state_machine.py
rg -n "resume_ckpt|live_checkpoint|resume-ckpt" dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py
rg -n "from \.scheduler|from dgtf_v2.scheduler" dgtf_engine --glob '*.py'
rg -n "def decide_from_round_log|def dynamic_adjust" dgtf_engine/dgtf_v2
rg -n "resume_ckpt|ckpt" dgtf_engine/dgtf_v2 --glob 'tests_*.py'   # 0 命中
```

## 6. 边界声明

- 已落地：`dgtf_engine/dgtf_v2/tension.py`（纯函数）、`LayerScheduler(tension_v1=…)`
  记录开关（默认关）、`tests_tension_scheduler.py`（19 项，全绿）。
- 未改引擎、`scheduler.py`、门禁；动作表（加圈/温度/停止）尚未接线，等开关放量。
- 用例是草案的落地子集：T/S/H 组已实现，R/X 组待接回滚与门禁后补。
- 阈值/权重为建议值，需 A/B 校准后再定稿。
