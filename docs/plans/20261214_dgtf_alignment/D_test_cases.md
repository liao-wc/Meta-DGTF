# D · 测试用例

- 日期：2026-12-14
- 性质：用例草案（未实现）；全部为**纯函数/假视图**级，不调 LLM、不花钱
- 建议落点：
  - `dgtf_engine/dgtf_v2/tests_tension_scheduler.py`（新增）
  - `dgtf_engine/dgtf_v2/tests_ckpt_resume.py`（新增；当前 `rg "resume_ckpt|ckpt" --glob 'tests_*.py'` 为 0 命中）
- 写法与现有 `tests_unified_state_machine.py` 一致：`unittest.TestCase`，进 `run_v2_tests` 自动发现

> **落地状态**：`tests_tension_scheduler.py` 已实现 19 项（覆盖 T/S/H 组与调度记录），
> 全绿；`tests_ckpt_resume.py` 与 R/X 组待回滚/门禁接线后补。

## 1. 张力计算（T）

| ID | Given | When | Then |
|---|---|---|---|
| T1 | both 视图 `defeated=2, undecided=1, threads=3`，`unknown=2`，`debt=1`，`needs_evidence`，最后一圈 `new=0` | `compute_tension(state, view)` | `0.0 ≤ T ≤ 1.0`；且 `T ≥ 0.6`（高张力） |
| T2 | 同上但 `defeated=undecided=threads=unknown=debt=0`，`new=3` | 同上 | `T < 0.33`（低张力） |
| T3 | 同一输入调用两次 | 同上 | 两次结果完全相等（纯函数） |
| T4 | 缺 `argument_graph` 字段 | 同上 | 该项按 0 计，且 `tension_inputs.missing` 含 `argument_graph`；不抛异常 |

## 2. 调度动作

| ID | Given | When | Then |
|---|---|---|---|
| S1 | `route=["0","1"]`，T=0.8（高） | `after_layer("1", view)` | route 增加 `both`；trace 有 `action="add"` |
| S2 | `route=["0","1","both","all"]`，T=0.1（低） | `before_layer("both")` | `action="skip"`，理由含“无张力信号”（保持现状） |
| S3 | 先 T=0.7（进入高），再 T=0.60 | 连续两次 `after_layer` | 第二次仍为 `high`（滞回未退出） |
| S4 | 先 T=0.2（低），再 T=0.40 | 连续两次 | 第二次仍为 `low`（滞回未进入中） |
| S5 | T=0.8，但 `budget.remaining()["tokens"]==0` | `plan_tension_actions(...)` | 不增加圈；动作记 `downgrade: budget` |
| S6 | T=0.8，`rounds_locked=True` | 同上 | 不加圈；只允许加层/回跳 |

## 3. 温度与停止

| ID | Given | When | Then |
|---|---|---|---|
| H1 | T=0.8，stage=`0` | `temperature_for(stage, T, base=0.6)` | `0.7`（+0.10） |
| H2 | T=0.8，stage=`1` | 同上 | `0.6`（不加温） |
| H3 | T=0.8，stage=`both`，`qtype="fact"` | 同上 | `0.6`（事实题不加温） |
| H4 | T=0.8，stage=`0`，base=0.80 | 同上 | `0.85`（封顶） |
| H5 | T=0.8，`round_log` 最后一圈无新增 | `min_gain_for(T)` | `0.05`（更愿意继续） |
| H6 | T=0.1 | 同上 | `0.10`（可停） |

## 4. 回滚 / 续跑

| ID | Given | When | Then |
|---|---|---|---|
| R1 | ckpt 含 `completed_layers=["0","1"]` | 以 `resume_ckpt` 重跑 | 0/1 层 calls=0，从 both 继续 |
| R2 | 同一失败 attempt 回滚两次 | 比对快照 | `restored_from` 相同；`artifacts_sha256` 相同 |
| R3 | 回滚 both 后 | 比对 `views["0"]/["1"]` | 与回滚前逐字节一致 |
| R4 | 回滚发生 | 检查 trace | 失败 attempt 仍存在；新增 `rollback` 记录 |
| R5 | ckpt 含 `tension_score=0.62` | 恢复 `LayerScheduler` | `state["tension_score"]==0.62` |

## 5. 红线

| ID | Given | When | Then |
|---|---|---|---|
| X1 | T=1.0，答案门判 `needs_evidence` | 调度动作 | 仍不得把答案标 `verified`；不得跳过事实门 |
| X2 | T=1.0，`max_tokens` 已耗尽 | 调度动作 | 不新增调用；记 `budget` 降级 |
| X3 | T=1.0，both 产物 `defeated` 非空 | all 层输入 | `defeated` 原样保留，不被清空 |
| X4 | `scheduler_priors()` | 检查 blob | 不含任何答案文本（现有判据保持） |

## 6. 确定性

| ID | Given | When | Then |
|---|---|---|---|
| D1 | 同一 `state+view`，`temp=0` | 跑两次 | T、band、动作序列完全一致 |
| D2 | 开关 `tension_v1=false` | 与今天同输入 | 产物逐字节一致（时间戳除外） |

## 7. 验收门槛

- 新增文件进 `run_v2_tests` 后，`docs/v2_tests_latest.json` 的 `files` 从 79 → 81（两个新文件）；
- 全部用例必须能在**无 API key、无本地模型**的环境跑；
- 不允许为了过判据把阈值写死在测试里（阈值从 `config` 读，测试显式传参）。
