# App V2.16.645

## 迭代：SA 副作用幂等账本（operation_id / durable execution 模式）

### 背景（2026 前沿实践）

长任务恢复后「重复发邮件 / 重复写文件」不是模型问题，而是执行层问题。
Durable execution 的共识做法是：在副作用发生前用确定性 `operation_id` 落账；
已完成的直接回放记录结果，崩溃中断的重新执行（at-least-once + 幂等键），
把「恰好一次」的最终语义交给工具自身。

### 实现

- 新增 `dgtf_engine/sa/operation_ledger.py`：
  - `operation_id(scope, tool, args, call_id)`：sha256(任务 scope + 工具 + 规范化参数 + call_id)，
    参数按 key 排序并裁剪，确定性；
  - `Ledger.begin/complete/fail`：JSONL 追加 `dgtf_memory/sa_operations/ledger.jsonl`
    （最多 5000 行原子轮转，线程锁，进程重启后按 run_scope 仍能回放）；
  - `Ledger.guard(...)`：只读工具原样执行；写类工具（未知工具按写类保守处理）
    先 `inflight`，`done` 直接回放，`failed` 可重试；
  - 脱敏：只存 scope hash / 工具名 / op_id / 状态 / 裁剪后的 tool result，不落 task/final 原文。
- `dgtf_engine/sa/autonomous.py`：
  - `Agent.__init__` 建 `self._op_ledger` 与 `self._op_scope`；
  - 主工具循环的通用执行分支（`_call_tool`）统一经 `guard(...)`；
  - 回放时 emit `operation_replay` 事件（进 trace，可观测）。
- 判据 `scripts/test_operation_ledger.py` 11 项（确定性、回放、跨实例持久化、
  只读不包裹、失败可重试、脱敏、接线静态判据）。

### 验证

- `test_operation_ledger.py` 11/11；`fast_gate` 61/61；`selftest` 627/627；
  SA runtime 29/29；上下文裁剪/工具配对既有判据全部保持通过。

### 影响面 / 回滚

- 只包裹通用分支的写类工具；并行只读工具、delegate/workflow/ask_user 等专链不受影响；
  账本写入失败时静默降级为原执行路径，不阻断工具调用。
- 回滚：移除 `operation_ledger.py`、`autonomous.py` 的 ledger 接线，回退版本与文档。
