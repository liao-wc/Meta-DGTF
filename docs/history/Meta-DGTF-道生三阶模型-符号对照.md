# Meta-DGTF-道生三阶模型 · 符号对照

> 本文回答一个问题：旧框架的 `0 / 1 / ing / & / ... / (all) / 道势能`，在当前的 `0 / 1 / both / all` 四层里分别是什么？
> 口径：**只写仓库里能找到的事实**；找不到实现的，明确写“未实现”。

## 1. 一句话

旧符号没有被丢掉，而是被**重新分配了职责**：`0/1` 从采样状态变成任务层，`&` 变成 both 层，`(all)` 变成 all 层，`...` 退化为层级续跑，`ing` 被吸收进“圈”与 both 的输入，`道势能` 没有实现。

## 2. 主对照表

| 旧符号 | 旧语义（原始对话） | 当前落点 | 代码位置 | 现状 |
|---|---|---|---|---|
| `0` | 潜藏 / 潜能 / 空；`0/ing` 入定 | **修行层**：摊开方面，不答不裁 | `dgtf_engine/dgtf_v2/contracts.py:31`；`layers_zero.py:323` | 语义收窄为“发散任务层” |
| `1` | 实际 / 结构 / 确定 | **研究层**：三态答案 + 弃权 + 引用 | `contracts.py:42`；`layers_one.py:85` | 语义收窄为“可判定性层” |
| `ing` | 过程 / 生成 / 时态算子 | 无独立层；= 螺旋圈数 + both 的输入文本 | 引擎 `:14168`、`:14179`、`:14202`；`--rounds` | **命名漂移**：只在提示词/日志里作“上游生成物” |
| `&` | 矛盾 / 张力共存，作为燃料 | **对撞层 both**：`tension_set` / `tension_from` / defeated / undecided | `contracts.py:53`；`layers_both.py:206`；引擎 `:14178`、`:18291` | 保留但降维：调度只用布尔 `tension_seen` |
| `...` | 递归展开 / 未完成 / 回滚缓冲 | **层级断点**：`resume_ckpt` / `live_checkpoint` | 引擎 `:27187`、`:27858`、`:35035`；`ckpt_binding.py:7` | **语义漂移**：无 token/KV 级回滚 |
| `(all)` | 全息整合 / 顿悟（不是终点） | **元层 all**：`ClosurePackage` + 残余风险 | `contracts.py:64`；`layers_all.py:20/73` | 语义迁移：不追求 1.0 |
| `/` | 转化门（采样切换） | 层间交接 + policy/jump 跳转 | `layer_state_machine.py:152/327/523` | 语义漂移：从采样门到流程门 |
| `道势能` | `entropy + grad_var`，取代固定温度 | **未实现**；温度固定默认 0.6 | 仅 `traversal_plan.py:15` 的静态角色名 `potential`；引擎 `:10964-10965` | **丢失** |
| `both` | 旧框架无此层 | 对撞层 | `contracts.py:53` | 新增层：把 `&` 提升为阶段 |
| `all` | 即 `(all)` | 元层 | `contracts.py:64` | 同义命名 |

## 3. 唯一的显式映射在代码里

`dgtf_engine/dgtf_v2/traversal_plan.py:13-33` 的 `PASSES`：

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
- `both = tension`（张力，即 `&`）
- `all = integration`（整合，即 `(all)`）

**缺的两格**：`ing`（角色表里没有）与 `potential` 的动态语义（这里只是角色名，不是旧框架里由熵+梯度方差算出的势能）。

## 4. 为什么新用户会以为“换了内核”

1. README/契约只写 `0/1/both/all`，不解释 `ing` 去哪了；
2. `&` 在提示词里还是 `&`，在契约里却叫 `tension_set`；
3. `(all)` 变成了 `all`，且明确不要求 1.0；
4. `道势能` 这个词在当前文档里几乎不出现。

## 5. 引用方式

- 产品/契约文档：用 `0/1/both/all`，首次出现时链到本文；
- 研究/商业文档：可以保留 `0/1/ing/&/all`，但需在本节加一句“符号对照见本文”；
- 代码标识符：层 id 只用 `"0"/"1"/"both"/"all"`；`&` 不作为字段名。

## 6. 证据命令

```bash
rg -n '"role": "(potential|structure|tension|integration)"' dgtf_engine/dgtf_v2/traversal_plan.py
rg -n "ing 输出|& · 对撞" dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py
rg -n "resume_ckpt|live_checkpoint" dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py
rg -n "势能|\bpotential\b" dgtf_engine dgtf_app docs README.md
```

> 本文件是 2026-12-14 符号审计的落地版；更完整的偏差分析见
> `docs/plans/20261214_dgtf_alignment/A_concept_alignment.md` 与 `A_drift_audit.md`。
