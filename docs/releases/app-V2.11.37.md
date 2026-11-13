# App V2.11.37 发布说明

日期：2026-11-13
主题：统一 Super Agent 会话视图汇聚 + DSH 完整事件流

## 改动

- **统一会话时间线**（`dgtf_app/server.py`）：新增 `/api/super_agent/unified/timeline`，聚合
  - 统一运行记录与步骤
  - 所有本地 Super Agent 会话历史（任务、状态、工具、结果、输出）
  - 当前 DSH 完整事件流（thinking / tool_call / tool_result / command / output）
  - 团队队列、子会话登记、四闭环状态
  - 附带 2s 时间线缓存与 8s DSH 事件缓存，避免 1.5s 轮询造成 RPC 压力。
- **统一会话视图**（`dgtf_app/static/app.js`、`style.css`）：统一总控时间线改为按来源/类型渲染汇聚事件，
  不再只显示 latest 单一会话步骤；显示来源（统一/本地/DSH/团队/四闭环）、类型（思考/工具/结果/命令/输出/状态/任务）、
  状态、会话、详情。
- 版本号 2.11.36 → 2.11.37，静态缓存标记 `2.11.37-unified-agg`。

## 验证

- 时间线接口实测：返回 151 条事件，来源 `unified/local/dsh/team/four_loop`，包含 DSH tool_call 与输出。
- 第二次调用命中缓存后延迟显著降低；DSH 完整事件缓存 8s，时间线缓存 2s。
- `node --check dgtf_app/static/app.js` PASS。
- `app_version_check.py` PASS。
