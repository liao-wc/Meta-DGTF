# App V2.11.39 发布说明

日期：2026-11-13
主题：子会话思考/工具事件纳入统一时间线

## 改动

- **任意 DSH 会话事件读取**（`dgtf_app/server.py`）：新增 `_sa_dsh_session_events`，通过 `session/list` 取 asOfSeq、`session/page` 读记录并复用 `_dsh_events_from_record`，支持读取子会话的 thinking / tool_call / tool_result / text。
- **统一时间线扩展**：最近 3 个子会话的真实事件进入统一视图，来源标记 `dsh_child`，不再只显示子会话状态和团队统一输出。
- **子会话事件缓存**：按会话 + limit 缓存 20 秒；时间线整体缓存 2 秒。
- 版本号 2.11.38 → 2.11.39，缓存标记 `2.11.39-unified-agg3`。

## 验证

- 时间线来源：unified / local / dsh / dsh_child / team / four_loop。
- 实测事件 169 条，其中子会话事件 33 条，含 thinking、tool_call、tool_result。
- 事件 id 唯一，第二次调用 0.02s，派发去重仍为 same run id。
- `node --check app.js` PASS。
