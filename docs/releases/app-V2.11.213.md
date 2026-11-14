# App V2.11.213 发布说明

日期：2026-11-14
主题：本地异步入口建会话限时

## 问题

no_queue 复测多次在请求阶段读超时：

TimeoutError: The read operation timed out

根因定位：新本地会话首条消息走 _agent_local_bind → DSH session/create，
DSH 冷启动/高负载时会同步阻塞，异步入口因此迟迟不返回。

## 修复

- session/create RPC 增加 timeout=15；
- full-access RPC 增加 timeout=10；
- 建会话失败或超时自动回退主会话；
- 避免异步入口被 DSH 冷启动长时间阻塞。

## 验证

py_compile 通过；重启后 no_queue 专项复测：

no_queue.accepted        PASS
no_queue.not_queued      PASS
no_queue.independent_jobs PASS
no_queue.finished        PASS
no_queue.all_jobs_settled PASS

版本号 2.11.212 → 2.11.213，缓存标记 2.11.213-local-bind-timeout。
