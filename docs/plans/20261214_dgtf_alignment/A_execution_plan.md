# A 执行计划 · 概念对齐与偏差审计

- 任务：20261214 DGTF 对齐计划 / 任务 A
- 日期：2026-12-14
- 性质：只读审计 + 新增文档；不修改生产代码、不修改 README/LICENSE、不提交 git
- 输出目录：`docs/plans/20261214_dgtf_alignment/`
- 基线：`main` @ `b0994e21`（2026-12-14 01:38:44 +0800），工作区已有 34 项先于本任务的改动（`tmp/git_baseline_20261214.txt`）

## 1. 本任务要回答的问题

1. `0 / 1 / ing`、`&`、`...`、`(all)`、`道势能` 这些旧符号，在当前仓库里到底落在哪一层、哪个文件、哪个函数、哪个调度信号？
2. 哪些是**命名漂移**（同义不同名/同名不同义）、哪些是**语义漂移**（含义被改写）、哪些是**可接受演化**（自然扩展、无需回退）？
3. 哪些点必须补文档，否则新用户会以为项目“换了内核”？

## 2. 审计范围（只读）

- `README.md`、`README.en.md`
- `docs/history/Meta-DGTF-道生三阶模型-来源与定义.md`、`...-版本演化史.md`
- `docs/Meta-DGTF-道生三阶模型-V2-三平面架构.md`、`docs/ontology/state_driven_layers_v1.md`
- `docs/research/README.md`、`docs/business/*.md`（旧符号仍在使用的地方）
- `dgtf_engine/dgtf_v2/`：`contracts.py`、`traversal_plan.py`、`layer_state_machine.py`、`layers_zero.py`、`layers_one.py`、`layers_both.py`、`layers_all.py`、`memory.py`
- `dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py`（当前生产引擎，1,867,141 字节）
- `dgtf_app/readout_catalog.py`（层视图读数）

## 3. 证据命令（全部可复跑）

```bash
# 旧符号在文档里的残留
rg -n "0/1/ing|0/1/both/all" docs README.md

# 唯一把旧符号映射成层角色的代码位置
rg -n '"role": "(potential|structure|tension|integration)"' dgtf_engine/dgtf_v2/traversal_plan.py

# 张力是否进入调度
rg -n "tension_seen|_tension_hint|threads_both" dgtf_engine/dgtf_v2/layer_state_machine.py

# 回滚/续跑的真实实现
rg -n "resume_ckpt|live_checkpoint|resume-ckpt" dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py

# F2–F5 契约落点
rg -n "def assemble_zero_package|def assemble_answer_set|def assemble_both_package|def assemble_closure" dgtf_engine/dgtf_v2

# 道势能是否还有代码
rg -n "势能|\bpotential\b" dgtf_engine dgtf_app docs README.md

# ing 是否还在 prompt 里
rg -n "ing 输出|& · 对撞|\(all\)" dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py
```

## 4. 产出

1. `A_concept_alignment.md`：主映射表（符号 → 旧语义 → 当前层/通道 → 代码落点 → 调度信号 → 证据 → 偏差性质）
2. `A_term_glossary.md`：术语表（中文名/英文名/定义/禁止混用词/推荐标识符）
3. `A_drift_audit.md`：命名漂移 / 语义漂移 / 可接受演化 / 必须补文档的 5 个点
4. `A_summary.md`：产出、证据、待决策项、下一步

## 5. 验收口径

- 每个符号至少一个代码位置 + 一个文档位置；找不到就明确写“未找到证据”。
- 主映射表覆盖 `0/1/ing`、`0/1/both/all`、`&`、`...`、`(all)`、`tension`、`rollback`、`potential`。
- 偏差审计区分“命名漂移/语义漂移/可接受演化”。
- 除本目录新增文件外，仓库无改动（`git status` 见 `TOTAL_summary.md`）。

## 6. 执行记录

- 2026-12-14：完成只读扫描与证据采集；A 组 5 份文档已生成。
- 2026-12-14（落地）：新增 `docs/history/Meta-DGTF-道生三阶模型-符号对照.md`，并从
  `README.md`、`docs/research/README.md`、商业信息归纳、Transformer 设计稿加引用。
- 引擎、LICENSE、历史归档未动；未提交、未推送。
