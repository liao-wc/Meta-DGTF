# App V2.16.652

## 迭代：SA 重复动作熔断（stuck-loop guard）

### 背景（2026 前沿实践）

Agent 卡死的常见形态不是「不会答」，而是同一工具+同一参数被连续重复调用
（读同一个文件、重试同一个失败命令）。执行层需要循环熔断，而不是无限消耗步数/上下文。

### 实现

- 新增 `dgtf_engine/sa/loop_guard.py`：`LoopGuard(max_streak=3)` 按连续相同
  `(tool, canonical_args)` 计数；参数 key 顺序归一；换工具/换参数/`reset()` 即重置。
- `dgtf_engine/sa/autonomous.py`：
  - `Agent.__init__` 建 `self._loop_guard`；
  - 主工具循环在分派前检查，连续第 3 次相同调用直接短路，返回
    `{"ok": false, "error": "repeat_action_blocked", "output": "...换策略..."}`
    作为 tool 结果交给模型，并 emit `loop_guard_blocked` 事件（进 trace 的 event.* span）。
- 判据：`scripts/test_loop_guard.py` 7/7；`eval_harness.py` 增 `loop_guard` 场景（9→10）。

### 验证

- `test_loop_guard.py` 7/7；eval **10/10**；`fast_gate` 61/61；`selftest` 627/627；
  SA runtime 29/30（唯一失败仍是外部 `GITHUB_TOKEN` 401 的 outbox.preflight）。

### 影响面 / 回滚

- 只短路连续重复的完全相同调用，不影响正常多步/读写循环；回滚需移除模块与循环接线，回退版本。
