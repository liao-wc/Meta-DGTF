# App 2.10.28

日期：2026-11-11
类型：PATCH

## 主题

DSH 隔离会话创建、项目内归档与追溯。

## 改动

- 新增 DSH session/create API。
- Super Agent 新增 dsh_isolated_task 工具。
- 隔离会话自动归档到 dgtf_memory/dsh_isolated_sessions/<session_id>/。
- 归档 meta.json / messages.json。
- App 新增 DSH 隔离会话 API 与配置面板。
- 隔离任务可追溯。

## 验证

- 隔离会话任务 1+1 = 2 PASS
- 归档目录存在 PASS
- meta/messages 归档 PASS
- App 全量检查 PASS
