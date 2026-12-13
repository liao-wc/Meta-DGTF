# A · 汇总

- 日期：2026-12-14
- 状态：完成（只读审计 + 新增文档）

## 1. 产出文件

| 文件 | 内容 |
|---|---|
| `A_execution_plan.md` | 执行前计划、范围、证据命令、验收口径 |
| `A_concept_alignment.md` | 主映射表（符号 → 旧语义 → 当前层/通道 → 代码落点 → 调度信号 → 证据 → 偏差性质） |
| `A_term_glossary.md` | 术语表 + 三条写文档硬规则 |
| `A_drift_audit.md` | 命名漂移 6 条、语义漂移 8 条、可接受演化 6 条、必补文档 5 点、文档残留清单 |
| `A_summary.md` | 本文件 |

## 2. 关键结论（给决策者看的 5 句）

1. **映射表其实已经存在，只是藏在代码里**：`traversal_plan.py:13-33` 把 `0/1/both/all` 映射成 `potential/structure/tension/integration`，缺的只是文档引用。
2. **`ing` 不是层，是“圈 + 上游生成物”**：它只活在 both 提示词与日志里，没有独立入口。
3. **`&` 不是纯留痕**：它通过布尔 `tension_seen` 影响跳过/加层/回跳/选层，但不影响圈数与温度。
4. **`...` 已退化为层级续跑**：有 `resume_ckpt`/`live_checkpoint`，没有 token/KV 级回滚。
5. **`道势能` 完全丢失**：全仓无实现；温度固定默认 0.6。这是“灵魂被工程噪音盖住”的最硬证据。

## 3. 证据命令

```text
rg -n '"role": "(potential|structure|tension|integration)"' dgtf_engine/dgtf_v2/traversal_plan.py
rg -n "tension_seen|_tension_hint|threads_both" dgtf_engine/dgtf_v2/layer_state_machine.py
rg -n "resume_ckpt|live_checkpoint|resume-ckpt" dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py
rg -n "def assemble_zero_package|def assemble_answer_set|def assemble_both_package|def assemble_closure" dgtf_engine/dgtf_v2
rg -n "势能|\bpotential\b" dgtf_engine dgtf_app docs README.md
```

## 4. 待决策项（不自行拍板）

| 编号 | 事项 | 选项 | 建议 |
|---|---|---|---|
| AD1 | `道势能` 是否要恢复为运行时变量 | (a) 不恢复，只作文档概念；(b) 以 `tension_score` 承接“势能”职能；(c) 真接动态温度 | 选 (b)：成本低、可审计、不碰答案；详见 D 任务 |
| AD2 | `ing` 是否要成为显式层 id | (a) 保持现状（圈 + 输入别名）；(b) 新增 `ing` 入口 | 选 (a)：新增层会动 F2–F5 与 route 契约，收益不明 |
| AD3 | 旧符号在研究/商业文档里是否统一 | (a) 保留 + 脚注；(b) 全部改成新术语 | 选 (a)：研究文档需要历史连续性 |
| AD4 | 来源分享 ID `44iynplni6iqr4am3f` 已不可访问 | (a) 换成可访问链接；(b) 改为引用本地 `docs/history/` | 选 (b)：仓库内自洽，不依赖外部 |

## 5. 建议下一步

- 进入 C（README 一致性）：A 已给出“文档残留清单”，C 可以直接出补丁建议。
- 进入 D（张力接回调度）：A 已定位 `_tension_hint` / `tension_seen` / `threads_both` 四个接入点。
- B（runtime 拆包）：A 的映射表可作为 `dgtf_runtime` 四个钩子的语义来源（potential/tension/rollback/converge）。

## 6. 边界声明

- 引擎、LICENSE、历史归档未修改；README 仅新增 1 行符号对照链接（C 组事实修正另计）。
- 新增 `docs/history/Meta-DGTF-道生三阶模型-符号对照.md` 并加 4 处引用。
- 所有“未找到证据”的结论已显式标注，没有编造代码位置。
