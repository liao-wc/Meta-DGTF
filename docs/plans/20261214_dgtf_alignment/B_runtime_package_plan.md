# B · `dgtf_runtime` engine-only 拆包方案

- 日期：2026-12-14
- 性质：只读审计 + 新增设计文档 + 新增原型目录（`packages/dgtf_runtime/`，未接入生产）
- 前置：`A_concept_alignment.md`、`A_term_glossary.md`
- 结论：**不需要把引擎“重写一遍”**。仓库里已经有半套可复用的纯模块（`contracts.py`、`traversal_plan.py`、`layer_state_machine.py`、`layers_*.py`），缺的是一个**稳定接口 + 依赖边界 + 迁移开关**。本任务交付这三样，外加一个能跑通 mock 的原型。

## 1. 现状：耦合到底在哪

| 层 | 文件 | 体积 | 是否已可复用 | 证据 |
|---|---|---|---|---|
| 执行面契约 | `dgtf_engine/dgtf_v2/contracts.py` | 10 KB | **是**：纯标准库、不依赖 LLM（文件头自述） | `contracts.py:1-6` |
| 层角色/路径 | `traversal_plan.py` | 1.7 KB | **是**：纯常量 | `traversal_plan.py:13-33` |
| 调度状态机 | `layer_state_machine.py` | 41 KB | **部分是**：纯逻辑，但 import `traversal_goal/state_jumps` | `layer_state_machine.py:1-36` |
| 四层组装 | `layers_zero/one/both/all.py` | 12/5/10/7 KB | **是**：输入 view dict，输出 package | `layers_*.py` 的 `assemble_*` |
| 双时态记忆 | `memory.py` | 17 KB | **部分是**：`scheduler_priors()` 只出数值 | `memory.py:302` |
| LLM/配置/编排 | `engine/Meta-DGTF-V2.4.6.py` | **1.87 MB** | **否**：顶部 `import openai`、`dotenv`、`yaml`、`jieba` | 引擎 `:85/88/94/100` |
| App/本地模型/SA | `dgtf_app/`、`dgtf_local_llm/`、`dgtf_super_agent/` | — | **否**：产品层 | `README.md:19-20` |

**结论**：耦合集中在“单文件引擎”里，而契约层本来就是干净的。拆包应该沿着 `contracts.py` 的边界切，而不是搬 1.87 MB。

## 2. 目标 / 非目标

### 目标

1. 一个**只依赖标准库**的 `dgtf_runtime`，能独立 `pip install`/`git clone` 子目录使用。
2. 四个稳定钩子：`potential()`、`tension()`、`rollback()`、`converge()`。
3. 一个 `DGTFRuntime.run(question, config)`，返回可序列化结果。
4. 与现有 V2 引擎的边界：**只允许 V2 → runtime**，runtime 不得反向 import App/引擎/本地模型。
5. 可回滚：生产默认不启用，`DGTF_RUNTIME=0` 走旧链路。

### 非目标

- 不搬 1.87 MB 单文件引擎；
- 不在本阶段接 App / Super Agent / 本地模型；
- 不改变任何 prompt、门禁、答案契约；
- 不做“大重构”（只做可回滚增量）。

## 3. 建议目录树

```text
packages/dgtf_runtime/
├── __init__.py                 # 导出 DGTFRuntime / HookContext / RunResult
├── hooks.py                    # 四个钩子的协议与 HookContext
├── runtime.py                  # 循环 + 契约校验 + 回滚 + usage/trace
├── adapters/
│   ├── __init__.py
│   └── openai_compat.py        # 标准库 urllib；可选；密钥不进日志
├── examples/
│   └── minimal.py              # 离线可跑：0→1→both→all
├── tests/
│   ├── conftest.py
│   └── test_runtime.py         # 12 项：契约/回滚/预算/依赖边界
└── README.md
```

`docs/plans/20261214_dgtf_alignment/` 里另有 6 份 B 文档（本文件在内）。

**新增，不移动**：现有 `dgtf_engine/dgtf_v2/*` 一个文件都不动。未来迁移只做“从 engine 调用 runtime”，不做反向。

## 4. 与现有模块的对应关系

| runtime 概念 | 现有可复用件 | 复用方式 |
|---|---|---|
| `validate_stage("0", …)` | `contracts.py:31` `LAYER_CONTRACTS["0"]` + `validate_result` | 原型里复制了最小判据；P2 改为直接 import `contracts.validate_result` |
| `potential()` | `layers_zero.assemble_zero_package`（`:323`）+ F5 生成（`:256`） | 钩子内部调用现有组装函数 |
| `converge(stage="1")` | `layers_one.assemble_answer_set`（`:85`） | 同上 |
| `tension()` | `layers_both.assemble_both_package`（`:206`）+ `ArgumentationFramework`（引擎 `:18291`） | 同上；`score` 为新增字段（见 D 任务） |
| `converge(stage="all")` | `layers_all.assemble_closure`（`:73`）+ `validate_closure`（`:194`） | 同上 |
| `rollback()` | `ckpt_binding.py:7` + 引擎 `resume_ckpt`（`:27187`） | 钩子只做“回到本步快照”，跨跑续跑仍由引擎负责 |

## 5. 分阶段实施

| 阶段 | 内容 | 改动面 | 验收 | 回滚 |
|---|---|---|---|---|
| **P0（本任务）** | 原型包 + 12 项判据 + 设计文档 | 仅新增 `packages/` 与 `docs/plans/` | `pytest packages/dgtf_runtime/tests -q` 全绿 | 删除目录即可 |
| P1（已实现） | 影子回放：`scripts/shadow_runtime_contract.py` 读 packed，用 `validate_stage` 复判并与 `validate_result` 比对 | 新增脚本，不改引擎 | 9 夹具 + 31 packed 用例：`contracts 接受 ⇒ runtime 接受` 0 违例 | 不启用脚本 |
| P2 | 引擎内 opt-in：`DGTF_RUNTIME=1` 时，四层契约组装走 runtime 钩子（仍在本进程） | 引擎少量调用点 | 原有 `tests_*.py` 全绿 + 新开关的 A/B | `DGTF_RUNTIME=0` |
| P3 | 独立包发布：`dgtf_runtime` 单独仓库/子包，App 通过适配器消费 | 仓库拆分 | 外部用户 `pip install dgtf-runtime` 可跑 `examples/minimal.py` | 保留 P2 的旧路径 |

> P0 已完成并验证：`12 passed`；`examples/minimal.py` 退出码 0。

## 6. 成功判据

1. `python -m pytest packages/dgtf_runtime/tests -q` → `12 passed`（已达成）。
2. AST 判据证明 runtime/hooks 不 import App/引擎/本地模型/网络 SDK（已达成，`test_runtime_imports_only_stdlib`）。
3. 契约判据与 `contracts.py` 同口径：缺 `aspects` / decidable 无 citation / all 缺 `not_do` 均拒绝（已达成）。
4. 回滚判据：失败后回退到本步快照、重试成功、产物不重复（已达成）。
5. P2 起：`DGTF_RUNTIME=0` 与 `=1` 在同一 packed 上产物一致（待做）。

## 7. 风险与对策

| 风险 | 表现 | 对策 |
|---|---|---|
| 二次实现漂移 | runtime 的校验与 `contracts.py` 分叉 | P1 影子回放做等价判据；P2 直接 import contracts，不再复制 |
| 钩子变成“第二个引擎” | 有人在钩子里塞检索/缓存/DB | 依赖边界 AST 判据 + 包体只允许标准库 |
| 生产误启用 | 默认走 runtime，行为变了 | 默认 `DGTF_RUNTIME=0`；开关只在 P2 存在 |
| 文档承诺过度 | README 写成“已拆包” | B 文档与 README 分离；未接生产前不写进 README |
| 新增顶层 `packages/` 影响仓库分类 | `repo_manifest`/完整性检查 | P0 仅原型；合入前跑 `scripts/release_process_check.py --pre-tag --no-scripts` 确认 |

## 8. 与政策的一致性

`README.md:371` 写明：“未来公开范围：仅允许独立的 engine-only 仓库和引擎 Release；不得直接公开本仓库。”
本方案正是这条政策的**技术前置**：先把 engine-only 接口与依赖边界做出来，才可能有一个“可公开的 engine-only 仓库”。详见 `B_summary.md` 与 C 任务的 C01 待决策项。
