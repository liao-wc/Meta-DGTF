# 20261214 DGTF 对齐计划 · 总汇总

- 日期：2026-12-14
- 来源：DeepSeek 分享对话 `g8xwhyma6is1z75opr` 的 ABCD 落地方案与总控提示词
- 执行范围：A 概念对齐 / C README 一致性 / B `dgtf_runtime` 拆包 / D 张力接回调度
- 基线：`main` @ `b0994e21`；执行期间巡检自动化于 05:10:41 另提交 `93eb9b57`（与本任务无关），
  本任务改动位于其之上、**未提交**
- 结论：四份设计 + 一份可运行原型已完成；**已按建议落地 C/A/B-P1/D-1/2**，未改生产引擎与 LICENSE，未提交 git。

## 0. 落地状态（2026-12-14 执行）

§1–§8 记录的是最初“只读审计 + 建议”的口径；以下为按建议落地后的实际状态。

| 组 | 已落地 | 位置 |
|---|---|---|
| C01 | 开源口径统一：§八 改为 public + Apache-2.0，删除 private/私有 | `README.md` §八 |
| C02/C03 | 快速开始与目录表统一到 V2.4.6 | `README.md` §三/§五 |
| C04/C05/C06 | 引擎 V2.4.6、App 2.16.636、“App 冻结”口径 | `README.md` §六/§九 |
| C07/C09 | V2 tests 79/79（1267/SKIP 1）、保真门 396/396 | `README.md` §四/§九 |
| C08 | 85/85 证据入库：旧 64 移入 `docs/history/`，85 覆盖 `docs/probe_layer_goals_latest.json` | 两份 JSON |
| C10/C11 | 快照唯一指针 20261212、banner 日期/版本 | `README.md`、`docs/README.md` |
| C12 | 失效分享 ID 改为本地来源文档 | `README.md` §一 |
| C13 | 关键数字补证据链接（V2/保真门/探针） | `README.md` |
| C-单一源 | `sync_readme_numbers.py` 扩到 V2/门禁/路径/App/快照/许可六类 | `scripts/sync_readme_numbers.py` |
| A | 符号对照落为正式文档，并从 README/研究/商业/设计稿引用 | `docs/history/Meta-DGTF-道生三阶模型-符号对照.md` |
| B-P1 | 影子回放：9 夹具 + 31 packed 用例，0 违例 | `scripts/shadow_runtime_contract.py` |
| D-1/2 | 张力纯函数 + `LayerScheduler(tension_v1=…)` 记录（默认关）+ 19 项判据 | `dgtf_v2/tension.py`、`layer_state_machine.py`、`tests_tension_scheduler.py` |

未落地（需 A/B 预算或版本化发布）：D 的动作接线（加圈/温度/停止）、B 的 P2/P3、许可证法务确认。

## 1. 交付物

### 文档（21 份，1,547 行）

| 组 | 文件 | 说明 |
|---|---|---|
| A（5） | `A_execution_plan.md`、`A_concept_alignment.md`、`A_term_glossary.md`、`A_drift_audit.md`、`A_summary.md` | 符号映射、术语、漂移审计 |
| C（4） | `C_readme_consistency_audit.md`、`C_single_source_plan.md`、`C_patch_suggestions.md`、`C_summary.md` | 14 条冲突、单一事实源、建议 diff |
| B（6） | `B_runtime_package_plan.md`、`B_api_contract.md`、`B_dependency_boundary.md`、`B_migration_rollback.md`、`B_minimal_example_plan.md`、`B_summary.md` | engine-only 拆包 |
| D（5） | `D_tension_scheduler_design.md`、`D_rollback_protocol.md`、`D_test_cases.md`、`D_contract_check.md`、`D_summary.md` | 张力强度 T、动作表、回滚协议、用例 |
| 总（1） | `TOTAL_summary.md` | 本文件 |

### 原型（9 个文件，611 行）

`packages/dgtf_runtime/`：`runtime.py`（241）、`hooks.py`（30）、`__init__.py`（23）、`adapters/openai_compat.py`（80）、`adapters/__init__.py`、`examples/minimal.py`（61）、`tests/conftest.py`、`tests/test_runtime.py`（150）、`README.md`。

### 落地改动（tracked）

修改：`README.md`、`docs/README.md`、`PROJECT_LAYOUT.md`、`scripts/sync_readme_numbers.py`、`docs/probe_layer_goals_latest.json`、`docs/research/README.md`、`docs/business/第一版.DGTF-信息归纳-20261122.md`、`docs/DGTF_Transformer_底层架构结合设计_20261126.md`、`dgtf_engine/dgtf_v2/layer_state_machine.py`。

新增：`docs/history/Meta-DGTF-道生三阶模型-符号对照.md`、`docs/history/probe_layer_goals_20261116.json`、`dgtf_engine/dgtf_v2/tension.py`、`dgtf_engine/dgtf_v2/tests_tension_scheduler.py`、`scripts/shadow_runtime_contract.py`，以及 `docs/plans/`、`packages/`。

## 2. 验证证据

| 检查 | 命令 | 结果 |
|---|---|---|
| 原型判据 | `python -m pytest packages/dgtf_runtime/tests -q` | **13 passed** |
| 张力判据 | `python -m pytest dgtf_engine/dgtf_v2/tests_tension_scheduler.py -q` | **19 passed** |
| 影子回放 | `python scripts/shadow_runtime_contract.py --limit 30` | **PASS**（9 夹具 + 31 packed，0 违例） |
| 最小示例 | `python packages/dgtf_runtime/examples/minimal.py` | 退出码 **0**，`ok=true`、`calls=4`、trace 四层 done |
| README 单一事实源 | `python scripts/sync_readme_numbers.py --check` | `README numbers OK`（扩展后 6 类检查） |
| App 版本一致 | `python scripts/app_version_check.py` | ok（README/PROJECT_LAYOUT/NAMING 均 2.16.636） |
| 发布文档一致 | `python scripts/test_release_docs_consistency.py` | **22 PASS / 0 FAIL** |
| 编译 | `python -m py_compile`（tension/scheduler/tests/两个脚本/runtime） | 0 错误 |
| 密钥扫描 | `rg -n "sk-[A-Za-z0-9]{8,}\|DGTF_API_KEY=…" docs/plans packages` | 0 命中 |
| 依赖边界 | `test_runtime_imports_only_stdlib`（AST） | 通过：runtime/hooks 不 import App/引擎/本地模型/网络 SDK |

## 3. 关键发现（每项都有代码/文档位置）

1. **映射表已存在，只是没写进文档**：`traversal_plan.py:13-33` 把 `0/1/both/all` 映射为 `potential/structure/tension/integration`；缺的是 `ing` 与 `potential`（动态势能）两格。
2. **`ing` 不是层**：只在 both 提示词（引擎 `:14168/14179/14202`）与日志里作为“上游生成物”存在。
3. **`&` 不是只留痕，但也没驱动节奏**：布尔 `tension_seen` 影响跳过/加层/回跳/选层（`layer_state_machine.py:195-200/253-256/302-306/507-509`），不影响圈数/温度/停止。
4. **`...` 是层级续跑**：`resume_ckpt`（引擎 `:27187`）+ `live_checkpoint`（`:35035`）+ `ckpt_binding.py:7`；无 token/KV 级回滚。
5. **`道势能` 已丢失**：全仓无实现，仅 `traversal_plan.py:15` 的静态角色名 `potential`；温度固定默认 0.6（引擎 `:10964-10965`）。
6. **README 最大硬伤是开源/私有自相矛盾**：`README.md:9`（Apache-2.0）vs `:364-365`（private/私有）；`LICENSE`/`README.en.md`/`docs/OPEN_SOURCE.md` 都站在开源一侧。
7. **门禁绿而 README 错的原因**：`sync_readme_numbers.py` 每类只改第一处，且完全不检查 V2 tests（73/73）、门禁 395/395、引擎路径（V2.4.0）、App 版本（2.16.624）、许可证。
8. **85/85 的证据不入库**：`docs/probe_layer_goals_latest.json` 是 64（tracked）；85 在 `outputs/_e2e_local/...`（gitignore），外部不可复核。
9. **生产调度器是 `LayerScheduler`，不是 EVOI/MPC 的 `Scheduler`**：后者只在 `orchestrator/shadow/tests` 与 SA native 使用；不能声称“生产已用 EVOI”。
10. **可拆包**：契约层（`contracts.py`、`layers_*.py`）本来就是纯逻辑；重依赖集中在 1.87 MB 单文件引擎顶部（`openai/dotenv/yaml/jieba`）。

## 4. 待决策项与实际选择

本轮“落地全部建议”即视为 owner 授权：CD1–CD4、AD1、AD2、BD1、DD1、DD2、DD5 均按建议执行；
仅 BD3（是否先拆 engine-only 子仓库）仍需 owner 在 P2 之后决定。

| 编号 | 事项 | 建议 |
|---|---|---|
| CD1 | 开源还是私有（README C01） | **确认开源**：改 §八 3 行即自洽；选私有要改 LICENSE/NOTICE/README.en/CI |
| CD2 | “App 冻结在 2.4.1”的措辞 | 改为“功能冻结于引擎 V2.4.1 时期，当前 APP_VERSION=2.16.636” |
| CD3 | 85/85 证据是否入库 | **复制到 `docs/probe_layer_goals_latest.json`（tracked）**，旧 64 移历史 |
| CD4 | 失效来源分享 `44iynplni6iqr4am3f` | 改引本地 `docs/history/...-来源与定义.md` |
| AD1 | 是否恢复“道势能” | 以 `tension_score` 承接其“势能”职能，不新增变量 |
| AD2 | `ing` 是否成为显式层 | 不新增；文档写清“圈 + 上游生成物” |
| BD1 | `packages/` 是否长期保留 | 保留（语义就是可独立发布物） |
| BD3 | 是否先拆 engine-only 子仓库 | 先做 P1 影子回放，再谈公开 |
| DD1 | `tension.score` 是否进 F4 | 只进 `packed.layer_scheduler.tension`（零契约变更） |
| DD2 | 温度上调范围 | 只 0/both；fact 题恒基线 |
| DD5 | 是否做 token 级回滚 | 不做；保持层级回滚 |

## 5. git 状态与边界证明

本任务对 tracked 文件的改动（全部可在 `git diff` 逐行复核）：

| 类型 | 文件 | 原因 |
|---|---|---|
| 修改 | `README.md` | C 组 14 条冲突修复 + 1 行 A 符号对照链接 |
| 修改 | `docs/README.md`、`PROJECT_LAYOUT.md` | 快照指针/版本/门禁数字同源 |
| 修改 | `scripts/sync_readme_numbers.py` | 扩 6 类检查（V2/门禁/路径/App/快照/许可） |
| 修改 | `docs/probe_layer_goals_latest.json` | 64 → 85（C08 证据入库） |
| 修改 | `docs/research/README.md`、`docs/business/第一版.DGTF-信息归纳-20261122.md`、`docs/DGTF_Transformer_底层架构结合设计_20261126.md` | A 符号脚注 |
| 修改 | `dgtf_engine/dgtf_v2/layer_state_machine.py` | D-2 张力记录开关（默认关） |
| 修改 | `docs/fast_gate_latest.json` | 本任务跑 fast_gate 的证据（61/61，2026-12-14T05:13:50） |
| 新增 | `docs/history/Meta-DGTF-道生三阶模型-符号对照.md`、`docs/history/probe_layer_goals_20261116.json` | A / C |
| 新增 | `dgtf_engine/dgtf_v2/tension.py`、`tests_tension_scheduler.py` | D-1/D-2 |
| 新增 | `scripts/shadow_runtime_contract.py` | B-P1 |
| 新增 | `docs/plans/**`、`packages/**` | 计划与原型 |

**未修改**：生产引擎 `engine/Meta-DGTF-V2.4.6.py`、`LICENSE`、`README.en.md`、
`docs/OPEN_SOURCE.md`、`dgtf_app/**`、`fast_gate.py`、任何门禁判定逻辑。

### 并发写入说明（重要）

工作区在本任务期间有**另一路自动化**（巡检/复核）持续写文件。为免误判，按时间分两段：

**基线（约 05:04 保存，34 项）里已经包含**（早于本任务，不是本任务产生）：

```text
 M scripts/reassess_audit_proposals.py        # 巡检修复（mtime 05:02:22，diff 自述“2026-12-14 巡检修复”）
 M docs/proposals_reassess_latest.json
?? docs/reports/proposals_self_review_20261214_0502.md
?? docs/reports/sa_daily_20261214.md
```

**巡检在提交 `93eb9b57` 之后又写入**（mtime 05:04–05:14，仍不是本任务产生）：

```text
 M docs/external_guardian_latest.json
 M docs/external_libs/ai.json
 M docs/external_libs/guardian.json
 M docs/external_libs/rules.json
 M dgtf_engine/dgtf_v2/answer_at_stop.py     # 注释自述“2026-12-14 巡检修复”，mtime 05:13:54
?? docs/cost_settlements/patrol_20261214_universe.packed.cost.json
?? docs/reports/patrol_20261214_0510_宇宙.md
```

**当前 git status 口径**（39 M / 2 D / 9 ??）：本任务 = 10 个 M + 7 个新增；
并发巡检 = 5 个 M + 2 个新增；其余为基线遗留。

判定依据：

1. 本任务的写操作只针对 §5 表内文件；并发文件（巡检 JSON/报告、`reassess_audit_proposals.py`）不在表内；
2. 上述文件的 mtime 晚于基线，且 `reassess_audit_proposals.py` 的 diff 注释明确写着“并发替换 docs/*.json”；
3. 本任务的改动都能在 `docs/plans/` 与本表找到对应产出，没有“无来源”的 tracked 修改。

> 截至本文件生成（05:10 左右）巡检仍在运行，`git status` 可能继续变化。若需要绝对干净的现场，请在巡检任务结束后再复核；本任务无法也不应回滚另一路自动化的写入。

## 6. 建议下一步

1. **D 的动作接线**（`rounds_extra` / 温度 / `min_gain`）：需新引擎版本 + A/B 预算；
   接线前保持 `tension_v1=false`，行为与今天逐字节一致。
2. **B 的 P2/P3**：P2 用 `DGTF_RUNTIME=1` 在引擎内 opt-in；P3 再谈独立包发布（BD3 待定）。
3. **门禁数字同步**：新增 `tests_tension_scheduler.py` 后，下一轮 `run_v2_tests` 会从 79 变 80；
   届时用 `python scripts/sync_readme_numbers.py --write` 回写 README，再跑 fast_gate。
4. **快照**：本轮未改 `docs/项目状态快照_*.md`；收束时另起 20261214 快照并更新指针。

## 7. 验收口径对照（来自总控提示词）

| 要求 | 状态 |
|---|---|
| A：映射表覆盖 `0/1/ing`、`&`、`...`、`(all)`、`tension`、`rollback`、`potential` | 已覆盖；无实现项显式标注 |
| C：开源/私有标为待决策；快速开始统一到 V2.4.6；门禁数字只留当前证据 | 已落地（CD1–CD4 按建议）；14 条冲突事实类已修 |
| B：runtime 不依赖 App/本地模型/SA；有 mock 测试与回滚开关 | 已达成：AST 判据 + 13 passed + 影子回放 PASS + `DGTF_RUNTIME=0` 方案 |
| D：张力有阈值与动作；回滚有检查点/幂等/留痕；守住“EML 不碰答案” | T 公式/滞回/动作表已实现为库；19 项判据；动作接线待发布 |
| git status 仅新增文档（+ 可选 packages） | 改动见 §5；另有并发巡检写入，见 §5 末 |

## 8. 一句话

这套东西没有停在哲学，也没有被工程噪音盖住——**映射、边界、回滚、张力入口都已落地为可执行的库与判据**；
剩下的只有两件：把张力动作接到引擎（需要版本化 + A/B），以及决定 engine-only 何时公开发布。

## 9. V2.4.7 收束（2026-12-14 执行）

### 9.1 已交付

| 项 | 内容 |
|---|---|
| 引擎 | `Meta-DGTF-V2.4.7.py`（从 V2.4.6 复制；张力动作 opt-in；runtime 影子复判 opt-in） |
| 张力 | `dgtf_v2/tension.py`；`LayerScheduler(tension_v1=…)`；`DGTF_TENSION_V1=1` 时加圈/升温/放宽 min_gain |
| runtime | `dgtf_v2/runtime_shadow.py`；`DGTF_RUNTIME=1` 时写 `packed.runtime_contract` |
| 判据 | `tests_tension_scheduler.py`（19）+ `tests_runtime_contract.py`（4） |
| 版本 | 8 处锚点、SA kernel 快照 2.4.7、docs index、矩阵/总览/App README |
| 发布 | `docs/releases/V2.4.7.md`、`V2.4.7-发布报告.md`、`V2.4.7-收束报告.md`、`docs/项目状态快照_20261214.md` |

### 9.2 门禁

| 门 | 读数 |
|---|---|
| fast_gate | **61 / 61 PASS**（05:45 复跑） |
| V2 tests | **84 / 84 · 1303 checks · SKIP 4**（05:42 复跑，302.7s） |
| audit70 | **71 / 0** |
| snapshot_numbers | **23 / 0** |
| kernel_snapshot | **PASS（2.4.7 / 2.4.7）** |
| release_process_check --pre-tag | **23 PASS / 7 FAIL / 3 N/A**（剩余项见 9.3） |

### 9.3 release_process_check 最终状态：24 PASS / 5 FAIL / 4 N/A

已修并转绿：版本 6 处锚点、发布产物、CHANGELOG、docs 索引、状态快照、App 版本、README 数字。
剩余 5 项全是“本版真跑证据”类，未用旧证据冒充（红线 10）：

| 失败项 | 原因 | 处置 |
|---|---|---|
| app_selftest 证据新鲜 | 重跑 PASS 627/0，但 `iso` 字段仍是 12-12（gate 复用旧时间戳） | 需单独重跑 gate 并确认写入新 iso |
| acceptance 证据新鲜 | 为给 probe 让出 8080 后端，本轮中止 | 单独窗口跑 `final_acceptance.py` |
| 证据时序 | 上述 3 项未更新 | 随重跑自然满足 |
| 四层保真门禁证据 | `fidelity_gate.py` 本轮有 1 项子检查红，未写新证据 | 需单独诊断后重跑 |
| 四层 probe 版本对齐 | V2.4.7 真跑 50 分钟未在窗口内完成（8080 被并发占用/单 case 超时） | 单独窗口跑 `probe_layer_goals.py --evidence docs/probe_layer_goals_latest.json` |

> 另：执行期间巡检自动化连续提交并做了 **PII 历史重写**（HEAD 从 `d0bc68bc9` → `ea5a7f3f1`）。
> 本任务的代码/文档已随 `d0bc68bc9` 入库（该提交被重写后仍在历史中），但提交信息不是本任务语义；
> 标签未打（pre-tag 模式），建议 owner 在巡检停机窗口单独做一次 `V2.4.7` 发版提交。
