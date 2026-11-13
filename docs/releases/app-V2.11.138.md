# App V2.11.138 发布说明

日期：2026-11-13
主题：闭环队列优先级仲裁（交互任务优先派发）

## 改动

- `dgtf_super_agent/src/closed_loop.py`：`queue_dsh_execution` 支持 `priority` 字段；
- `dgtf_app/server.py`：闭环派发 worker 按 `priority` 降序、创建时间升序选取待派发行；统一 Super Agent 团队派发使用 `priority=5`（交互任务优先于后台任务），减少多会话并发时的队列积压等待。
- 版本 2.11.137 → 2.11.138，缓存串 `2.11.138-a`。

## 验证

- `py_compile` 通过；队列行新增 `priority` 字段，派发顺序可按优先级仲裁。
- 分片验收中 `unified_control` 团队派发曾因队列积压长时间 pending，本改动用于缓解该场景。
