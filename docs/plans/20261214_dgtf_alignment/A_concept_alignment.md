# A · 概念对齐表：`0/1/ing` ↔ `0/1/both/all`

- 日期：2026-12-14
- 性质：只读审计结论（可复跑证据见文末）
- 一句话结论：**旧符号没有被丢弃，而是被重新分配了“职责”**。`0/1` 从状态位变成层目标，`&` 变成 both 层，`(all)` 变成 all 层，`...` 退化为层级续跑，`ing` 被吸收进“圈”与 both 的输入，`道势能` 在代码里已经不存在。

## 1. 主映射表

| 符号 | 旧语义（上一轮对话 xi4pj6zor118ierc17） | 当前层 / 通道 | 代码落点（文件:行/函数） | 调度信号 | 证据文件 | 偏差性质 |
|---|---|---|---|---|---|---|
| `0` | 潜藏 / 潜能 / 空；`0/ing` 入定，注入噪声打破惯性 | 修行层（发散，不答不裁不闭合） | `dgtf_engine/dgtf_v2/contracts.py:31` `LAYER_CONTRACTS["0"]`；`layers_zero.py:323` `assemble_zero_package`；引擎 `Meta-DGTF-V2.4.6.py:26008` F5 挂载 | `state["unknown_n"]`（悬置数）、`state["amps0"]`、`novelty_curve` | `docs/Meta-DGTF-道生三阶模型-V2-三平面架构.md` §3.1；`traversal_plan.py:15` `role: potential` | **语义收窄**：从“潜能状态”变成“探索型任务层”；不再有噪声注入/温度参数 |
| `1` | 实际 / 结构 / 确定；`1/ing` 结构进入过程 | 研究层（三态答案 + 弃权 + 引用） | `contracts.py:42` `LAYER_CONTRACTS["1"]`；`layers_one.py:85` `assemble_answer_set`；引擎 `:25955` F3 | `state["answers1"]`、`state["citations1"]`、`coverage`、`debt_set` | 三平面 §3.2；`traversal_plan.py:16` `role: structure` | **语义收窄**：从“结构位”变成“可判定性收敛层” |
| `ing` | 过程 / 生成 / 时态算子；三者互为相位 | **未成为独立层**；存活为“圈”与 both 层的输入文本 | 引擎 `:14177-14204` both 提示词“从 **ing 输出** 里沉淀”；`:14168` `【ing 输出】`；`:12118` 打印 `ing 输出 N 字` | 每层 `--rounds` 的螺旋圈数；both 读 `collision`（=ing 输出） | `README.md:68-75`（圈数螺旋）；`docs/history/...-来源与定义.md:7` | **命名漂移（最大）**：层 id 里没有 `ing`，只在 prompt 与日志里作为“上游生成物”的代称 |
| `&` | 矛盾 / 张力共存；`10&...0`，矛盾作为持续燃料 | 对撞层 both（论证场，不强行裁决） | `contracts.py:53` `LAYER_CONTRACTS["both"]`；`layers_both.py:206` `assemble_both_package`；引擎 `:14178` 提示词“你处于【& · 对撞沉淀】”；`:26003` F4 | `state["tension_seen"]`（布尔）、`state["threads_both"]`、`adjudications` | 三平面 §3.3；引擎 `:18291` `ArgumentationFramework`、`:18425` grounded | **保留但降维**：`&` 仍是 both 层的一等产物（`tension_set`/`tension_from`），但调度只用布尔，不用强度 |
| `...` | 递归展开 / 未完成 / 回滚缓冲（撤回错误步骤） | 层级断点与续跑；**不是** token 级回滚 | 引擎 `:27187` `resume_ckpt` 参数、`:27858` `live_checkpoint`、`:35035` 默认 `live_checkpoint: True`、`:36120` CLI `--resume-ckpt`；`ckpt_binding.py:7` `bind_resume_ckpt` | `resume` / `live_checkpoint` / 失败重跑，不进调度评分 | `docs/ontology/resume_ckpt_cli_20261105.md`；三平面 §「圈内检查点」 | **语义漂移**：从“句内撤回生成”变成“层级续跑”；无 KV/token 级回滚 |
| `(all)` | 全息整合 / 顿悟；但被上一轮明确提醒“不是终点，是此刻全息快照” | 元层 all（决策级闭合） | `contracts.py:64` `LAYER_CONTRACTS["all"]`；`layers_all.py:20` `ClosurePackage`、`:73` `assemble_closure`；引擎 `:25937` F2 | `state["actions_all"]`、`state["residual_all"]`、`decision_goal` | 三平面 §3.4；`traversal_plan.py:18` `role: integration` | **语义迁移**：从“顿悟终点”变成“闭合包 + 残余风险”；README 明确 `all` 不追求 1.0 |
| `/` | 转化门；`logits(1)-entropy(0) > θ` 触发硬切换 | 层间交接与 policy 跳转；无独立算子 | `layer_state_machine.py:152` `_entry_route`、`:327` `request_jump`、`:523` `request_policy` | 入口 policy（ascend/descend/dialectic）、jump/policy 队列 | `docs/ontology/traversal_engine_design_v1.md` | **语义漂移**：从“采样策略切换”变成“层/路径跳转” |
| `道势能` | `entropy + grad_var`，取代固定 `temperature` | **无对应实现** | 仅 `traversal_plan.py:15` 的静态角色名 `potential`；引擎无该变量 | 无 | 全仓检索仅命中评估数据，不命中代码/文档 | **丢失**：动态温度/势能被固定温度（引擎默认 0.6）取代 |
| `both` | 旧框架无此层；`&` 是对撞关系 | 对撞层 | 同上 | `tension_seen` / `decision_goal` 触发新增或回跳 | 三平面 §3.3 | **新增层**：把 `&` 从关系提升为阶段 |
| `all` | 即 `(all)` | 元层 | 同上 | `threads_both>0` 或 `decision_goal` | 三平面 §3.4 | **同义命名**：`(all)` → `all` |
| content / context / self | 旧框架未明确三通道 | 三通道并行记忆 | 引擎 `:8634` `ChannelTracker`、`:9176` `MemoryChannel` | 三通道读数，不直接改答案 | 三平面 §1；`README.md:77` | **新增**：可接受演化 |
| 悬置 / 债务 | 旧框架的“未完成/... ” | 0 层 `suspensions`、1 层 `debt_set` | 引擎 `:7839` `_reopen_closed_debt`、`:8023` 无进展迁向不可判定；`contracts.py:36/47` | `unknown_n`、`debt`；悬置不打分 | `README.md:350`（红线 2/3） | **制度化**：可接受演化 |
| 三平面（EML/调度/契约） | 旧框架无 | 知识面 / 控制面 / 执行面 | `memory.py`、`scheduler.py`、`contracts.py`；引擎 `:21957` 创建 `LayerScheduler` | `scheduler_priors()`（只给数值） | 三平面全文；`memory.py:302` | **新增**：可接受演化（架构级） |

## 2. 唯一的“显式映射表”在代码里，不在文档里

`dgtf_engine/dgtf_v2/traversal_plan.py:13-33` 的 `PASSES` 已经把旧符号写成了角色：

```python
"ascend": [
    {"layer": "0",    "role": "potential"},
    {"layer": "1",    "role": "structure"},
    {"layer": "both", "role": "tension"},
    {"layer": "all",  "role": "integration"},
]
```

- `0 = potential`（潜能）
- `1 = structure`（结构）
- `both = tension`（张力，即旧 `&`）
- `all = integration`（整合，即旧 `(all)`）

**缺的那一格是 `ing`**：角色表里没有 `ing`，它被吸收进“每层跑几圈”的螺旋与 both 的输入文本。
**另一个缺口是 `potential`**：这里只表示“0 层的角色名”，不是旧框架里那个由熵+梯度方差算出的动态势能。

> 结论：这张表本身就足以回答“新用户以为换了内核”的疑问，但它没有被 README 或 `docs/history/` 引用。A 的核心交付就是把它抬到文档层（见 `A_drift_audit.md` §4 的 5 个必补点）。

## 3. 旧语义的权威出处

上一轮对话（share `xi4pj6zor118ierc17`）里对方给出的符号表与代码映射：

| 符号 | 旧代码映射 | 旧效果 |
|---|---|---|
| `0/ing` 入定 | `warmup` + 初始注入噪声 | 打破惯性，避免一上来套模板 |
| `1 & 0` 并行 | `left_logits`（确定）与 `right_logits`（随机）强制共存 | 稳妥与大胆兼顾 |
| `/` 转化门 | `divergence > 0.3` 切换采样 | 以张力大小为阀门 |
| `...` 递归展开 | `rollback` 缓冲 + 自洽性检查 | 允许撤回错误步骤 |
| `(all)` 全息整合 | 每 10 步全局重构损失检测 | 在整体性最高点截止 |
| 道势能 | `entropy + grad_var` | 取代固定 `temperature` |

这张表是判断“漂移”的基准；当前仓库只在 prompt 词与角色名里保留了 `ing`/`&`/`(all)` 的字样，运行机制已经换成三平面 + 四层契约。

## 4. 三句话结论

1. **`0/1` 还在，但含义从“状态位”变成“任务层”**：`0` 不再是被采样的潜藏分布，而是要跑满圈数、产出 aspect/probe 的修行层；`1` 不再是确定 token，而是三态答案与弃权。
2. **`&` 与 `(all)` 保住了名字和产物，但驱动方式变了**：`&` 由 LLM 在 both 层显式产出 `tension_from`，再由 `ArgumentationFramework` 标 defeated/undecided；`(all)` 变成 `ClosurePackage`，不再要求“顿悟到 1.0”。
3. **`ing` 与 `道势能` 是真正的断点**：`ing` 只剩“上游生成物”的称呼，`道势能` 完全没有实现。若要把“灵魂”接回来，应当补的是这两个，而不是再改层名。

## 5. 证据命令与结果摘要

```text
$ rg -n '"role": "(potential|structure|tension|integration)"' dgtf_engine/dgtf_v2/traversal_plan.py
15:        {"layer": "0", "role": "potential"},
16:        {"layer": "1", "role": "structure"},
17:        {"layer": "both", "role": "tension"},
18:        {"layer": "all", "role": "integration"},

$ rg -n "ing 输出|& · 对撞" dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py
12118:  🔥 ing 输出 {len(view.collision)} 字
13911:  本次 ing 输出里的每一句…
14168: 【ing 输出】
14179: 你处于【& · 对撞沉淀】。

$ rg -n "resume_ckpt|live_checkpoint" dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py
27187: resume_ckpt: str = "",
27858: # ★ 跑中快照：长跑中断不再全丢…
35035: "live_checkpoint": True,

$ rg -n "势能|\bpotential\b" dgtf_engine dgtf_app docs README.md
dgtf_engine/dgtf_v2/traversal_plan.py:15: {"layer": "0", "role": "potential"},
（其余命中均为评估数据里的“势能”字样，非代码/机制）
```

> 未找到证据的项已在表中标注（`道势能` 无实现、`ing` 无独立层）。不编造。
