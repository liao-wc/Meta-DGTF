# Meta-DGTF App V2.16.361

## 心跳修复

- 心跳线程使用 `__import__("time")`，避免 worker 作用域无 `_time`。
- 每 2s 更新 elapsed_s。
