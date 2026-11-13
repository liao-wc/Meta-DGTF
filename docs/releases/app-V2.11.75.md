# App V2.11.75 发布说明

日期：2026-11-13
主题：新增总存储，汇总 Super Agent / DSH Agent / App 数据

## 改动

- 新增总存储：

  dgtf_memory/total_store.sqlite3

- 三张汇总表：
  - sa_sessions：Super Agent 本地会话历史
  - dsh_conversations：DSH 对话记录
  - app_records：App 状态、Agent 配置、会话绑定、统一调度、时间线缓存
- 新增模块 dgtf_app/total_store.py：
  - sync_all：同步三类来源
  - status：状态与计数
  - query：查询 sa/dsh/app
- watchdog 启动后每 120 秒后台同步一次；
- 新增接口：
  - GET /api/total_store/status
  - POST /api/total_store/sync
  - GET /api/total_store/query?kind=sa|dsh|app&limit=N
- 总存储是汇总/索引，不替换各子系统自己的持久化；
- 版本号 2.11.74 → 2.11.75，缓存标记 2.11.75-total-store。

## 验证

- 首次同步约 0.53 秒；
- total_store.sqlite3 约 12.99 MB；
- 计数：sa_sessions=9513，dsh_conversations=282，app_records=5；
- status/query 接口实测返回正常；
- python -m py_compile server.py/total_store.py PASS；
- node --check app.js PASS。
