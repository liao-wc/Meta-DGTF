# App V2.11.91 发布说明

日期：2026-11-13
主题：DSH Job 默认读取主会话

## 问题

- App 的当前 pin 可能是子会话（selected_kind=child）；
- /api/super_agent/dsh_jobs 之前默认读 pin 会话，导致看不到主 DSH 会话的后台 Job；
- watchdog 也监控不到主会话 Job。

## 改动

- dsh_jobs 默认读取 app_conversation_state.main_session_id；
- 返回值新增：
  - session_id
  - session_source = main / explicit / pinned
  - requested_session_id
- 显式 ?session_id= 仍优先；
- watchdog 与 health 默认监控主 DSH 会话；
- 验收新增 dsh_jobs.default_main；
- 版本号 2.11.90 → 2.11.91，缓存标记 2.11.91-dsh-main-jobs。

## 验证

default dsh_jobs 实测：

- ok=true
- session_id=session-e1e0aa52...
- session_source=main
- running_count=1
- scanned=1547

super_agent_runtime_check.py 全部 PASS
