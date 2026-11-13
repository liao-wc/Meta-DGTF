# App V2.11.43 发布说明

日期：2026-11-13
主题：本地任务优先级队列

## 改动

- **本地任务优先级**（`dgtf_app/server.py`）：
  - `/api/agent/local/chat/async` 支持 `priority` 0–9（数字越小越优先，默认 5）；
  - 本地会话队列按 priority 排序，队列位置按排序后计算；
  - 统一运行 `/api/super_agent/unified/run` 支持 `priority` 并透传本地执行。
- **队列可观测**：`/api/agent/local/jobs` 新增 `queues`，返回每个会话的 position/priority/task。
- 新增 `scripts/super_agent_priority_check.py` 并加入全量验收套件 `local_priority`。
- 版本号 2.11.42 → 2.11.43，缓存标记 `2.11.43-priority`。

## 验证

优先级验收 PASS：
- A 正在运行；
- C priority=1 排在 position 1；
- B priority=9 排在 position 2；
- 取消后队列清理。
