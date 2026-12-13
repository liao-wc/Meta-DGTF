# D · `...` 回滚协议

- 日期：2026-12-14
- 性质：设计草案；**未修改引擎**
- 结论：当前 `...` 的真实实现是**层级断点/续跑**，不是 token 级回滚。本文把这个现状固化成协议，并明确它做不到什么。

## 1. 现状证据

| 机制 | 位置 | 行为 |
|---|---|---|
| 跑中快照 | 引擎 `:27858-27865` | `live_checkpoint`（默认 true）长跑中断可找回 |
| 默认配置 | 引擎 `:35035` | `"live_checkpoint": True` |
| 续跑参数 | 引擎 `:27187-27199` | `resume_ckpt=<路径>` 复用已完成层，不重跑 |
| CLI | 引擎 `:36120`、`:36512` | `--resume-ckpt` |
| 绑定 | `ckpt_binding.py:7` | `bind_resume_ckpt(pack, ckpt_dir)` 把产物绑定到 ckpt 目录 |
| 恢复调度状态 | 引擎 `:29584-29614` | 新建 `LayerScheduler` 后，从 `_resume["layer_scheduler"].jump_stack` 恢复父子帧栈（`:29610-29614`） |
| 计划落点 | `docs/圈内检查点-设计.md` | 圈内检查点的设计说明 |
| 无专门判据 | `rg "resume_ckpt|ckpt" dgtf_engine/dgtf_v2 --glob 'tests_*.py'` | **0 命中**（这是缺口） |

## 2. 粒度

| 粒度 | 是否支持 | 说明 |
|---|---|---|
| 跑（run） | 是 | `resume_ckpt` 跨跑续跑 |
| 层（layer） | 是 | 复用已完成层，不重跑 |
| 圈（round） | 部分 | `live_checkpoint` 在圈边界落盘 |
| 步骤（step） | 否 | 无 step 级快照 |
| token / KV cache | 否 | 无 logits/KV 快照；旧框架的 `rollback_buffer` 未实现 |

## 3. 协议

### 3.1 检查点记录（建议 schema）

```json
{
  "schema": "dgtf.ckpt.v1",
  "run_id": "…",
  "stage": "both",
  "round": 2,
  "attempt": 1,
  "created_at": "2026-12-14T05:10:00+08:00",
  "artifacts_sha256": "…",
  "layer_scheduler": { "state": { "tension_score": 0.62 }, "trace": [] },
  "completed_layers": ["0", "1"]
}
```

- 只追加，不覆盖历史检查点（保留最近 N 个，N 可配）。
- `artifacts_sha256` 用于判定“是否同一份产物”，支持幂等。

### 3.2 状态机

```text
idle → checkpointed → failed → rolling_back → restored → retried → done
                                       └──────────────→ abandoned（留痕）
```

| 状态 | 允许动作 | 留痕字段 |
|---|---|---|
| `checkpointed` | 进入下一层/圈 | `ckpt_path` |
| `failed` | 触发回滚 | `error_type`、`error_msg` |
| `rolling_back` | 只恢复快照，不重算 | `rollback_of`（指向失败的 attempt） |
| `restored` | 重试或放弃 | `restored_from`、`restored_at` |
| `retried` | 新 attempt 执行 | `attempt` 递增 |
| `abandoned` | 结束 | `reason` |

### 3.3 幂等

- 幂等键：`run_id + stage + round + attempt`。
- 同一键重复执行：只允许写一次产物；第二次命中 `artifacts_sha256` 相同则跳过。
- 回滚本身幂等：多次 `restore` 结果一致（快照只读）。
- 事件溯源：EML 侧只追加，`supersedes` 指向旧事件，不物理删除（`memory.py` 的既有语义）。

### 3.4 回滚窗口

- 只回退到**本层开始前**的快照（`checkpoints[-1]`）。
- 不跨层回退；要跨层重来，用 `resume_ckpt` 指定更早的层集合（显式、可审计）。
- 窗口大小 = 1 个 stage/round；不做多级 undo 栈。

### 3.5 失败留痕（不删行）

- 失败写 `view.errors` / `packed.runtime.errors` / `packed.layer_scheduler.trace`。
- 回滚写 `trace: {action: "rollback", why, restored}`。
- 被回滚的尝试**保留** attempt 记录，不覆盖。
- 不删除任何历史 `packed`。

## 4. 三条硬约束

1. **回滚不重写前层答案文本**：只允许重跑当前层；前层 `views[layer]` 原样复用。
2. **回滚不删证据**：错误、失败产物、attempt 记录都保留。
3. **回滚不越过契约**：恢复后仍要过 `validate_result`（`contracts.py:177`）；不因为“回滚过”就放行。

## 5. 与 `resume_ckpt` 的关系

| 维度 | 本协议（`...`） | `resume_ckpt` |
|---|---|---|
| 触发 | 本跑内某层失败 | 人工/中断后续跑 |
| 范围 | 当前层 | 已完成层集合 |
| 入口 | `LayerScheduler` 的失败分支 | CLI `--resume-ckpt` / 引擎参数 |
| 共享 | 同一份 ckpt 结构、同一个 `ckpt_binding` | 同左 |
| 差异 | 自动、短暂 | 手动、跨进程 |

一句话：**`...` = 自动的单层回滚；`resume_ckpt` = 手动的跨跑续跑。两者共用检查点格式，但语义不同，不能互相冒充。**

## 6. 要做到 token 级回滚，还缺什么

| 缺口 | 说明 |
|---|---|
| 生成状态快照 | 需要每步 logits/KV 或至少 token 索引；当前引擎只存文本与计数 |
| 采样可重放 | 默认温度 0.6 不可复现（README `:215` 已记录）；需 `temp=0` 或固定 seed |
| 撤回语义 | 文本撤回会影响答案门/引用；需重新跑门，成本高于收益 |
| 判据 | 无 token 级回滚测试；现有 0 命中 |

**建议**：保持层级回滚，不追 token 级；把“撤回一句错话”交给“重跑该层 + 保留旧 attempt”表达。这与红线“失败留痕，不删行”一致。

## 7. 验收

| 判据 | 命令/方式 | 通过线 |
|---|---|---|
| 续跑复用已完成层 | 同一 ckpt 二次运行 | 已完成层 calls=0 |
| 回滚幂等 | 同一失败重放 3 次 | `artifacts_sha256` 一致 |
| 不删证据 | 回滚后检查 trace | 失败 attempt 仍在 |
| 不重写前层 | 回滚 both 后比对 `views["0"]/["1"]` | 逐字节一致 |
| 恢复调度状态 | ckpt 含 `tension_score` | 恢复后值一致 |
