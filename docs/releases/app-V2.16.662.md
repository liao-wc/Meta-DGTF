# App V2.16.662

## 修复：自反馈自测被 unlink 拒绝卡死 21 小时并无转刷屏

### 现象

`_app_err_8765.log` 出现 **3532 条**同内容记录，全部指向同一个文件：

```
[safe-delete][SAFE_DELETE_BULK_CONFIRM_REQUIRED] {"count":100,"threshold":100,
 "scope":"turn","targets":["dgtf_memory\\self\\practice\\roundtrip.txt"]}
```

同时 `dgtf_memory/self/feedback_state.json` 的 `updated` 停在 2026-12-22T22:39
（已 21h 未更新，`runs` 停在 2048），而 `roundtrip.txt` 的 mtime 只有几秒前——
说明自主循环在反复重排同一轮自测。

### 根因

`dgtf_engine/sa/self_feedback.py`：

- `practice()` 在写完/读回校验后 `p.unlink(missing_ok=True)` **没有 try 保护**；
  safe-delete 拒绝时抛 `PermissionError` → 整个 `practice()` 中断；
- `tick()` 先 `practice()` 再 `quiz()`/`consolidate()`，最后才 `d["last_run"] = now`
  写状态。practice 抛异常导致 **`last_run` 永远写不进去** ⇒ 600s 节流条件
  `now - last_run < INTERVAL` 永远不成立 ⇒ `autonomy` 每轮（~20s）重试同一失败，
  形成自持刷屏循环，且 quiz/记忆整理 21 小时没有真正跑过。

### 修复

- `practice()`：`p.unlink(...)` 包裹 `try/except`——清理只是收尾步骤，
  其失败不得否决已通过的 write/readback 校验；`file_roundtrip` 判据结果不变。
- `tick()`：`practice()` / `quiz()` / `remediate_failures()` / `consolidate()`
  逐阶段兜底，任一阶段异常记 `{"ok": False, "error": ...}` 后继续，
  确保走到末尾写入 `last_run`（节流立即生效）。
- 新增 `scripts/tests_self_feedback.py`（3 项，自带变异体）：
  - mock `Path.unlink` 抛 `PermissionError` → `practice()` 不得抛且
    `file_roundtrip.ok=True`；未修前该用例直接红；
  - `practice` 抛异常时 `tick(force=True)` 仍写 `last_run`/`runs`，
    且 `last_practice.ok=False` 带 error；
  - 失败后下一轮非强制 tick 必须 `skipped: not_due`（节流生效）。
- 接进 `fast_gate`（`sa_self_feedback`）与 `final_acceptance` STEPS；
  `tests_acceptance_semantics.py` A5f 清单 62→63。

### 验证

- 新判据 3/3 PASS；变异体（移除 unlink 的 try）立即 `FAIL practice_tolerates_unlink_error`。
- 重启后 `feedback_state.json` 的 `updated` 恢复正常推进，
  `_app_err_8765.log` 不再新增 roundtrip 记录。

### 影响面 / 回滚

仅影响 `self_feedback` 的清理步骤与阶段异常兜底；回滚只需还原两处 try 并回退版本。
