# App V2.11.50 发布说明

日期：2026-11-13
主题：首屏统一视图改为聚合时间线

## 改动

- **首屏统一会话不再显示单一 DSH 主会话实时视图**：
  - `startUnifiedSaHome` 进入时设置 `window.__saUnifiedActive=true`；
  - 停止 DSH transcript 轮询与 DSH 单会话 embed；
  - 不覆盖统一聚合视图。
- **首屏聚合时间线**：
  - 新增“汇聚过程 · 所有会话的思考/工具/命令/输出”；
  - 每 1.5 秒轮询 `/api/super_agent/unified/timeline`；
  - 渲染器支持指定容器，统一配置页与首屏共用同一套事件渲染。
- 统一任务结束后停止首屏时间线轮询，避免后台空转。
- 版本号 2.11.49 → 2.11.50，缓存标记 `2.11.50-home-agg`。

## 验证

- `node --check app.js` PASS。
- 时间线接口与统一视图仍由既有 timeline/priority/retry/cancel 验收覆盖。
- 首屏聚合时间线包含 unified/local/dsh/dsh_child/team/four_loop/scheduler 事件。
