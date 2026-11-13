# App V2.11.81 发布说明

日期：2026-11-13
主题：本地任务 30 分钟生命周期与超时报告

## 改动

- 本地执行最大墙钟时间从硬编码 900 秒改为配置项：
  - 默认 1800 秒（30 分钟）
  - 可用 DGTF_LOCAL_MAX_WALL_SECONDS 覆盖
- watchdog 的硬超时从 300 秒改为 1800 秒；
- 保留 120 秒无进展卡死判定；
- 超时后：
  - 取消 DSH 执行会话；
  - 返回明确超时报告；
  - 保留已有部分输出并追加终止说明；
- health/metrics 暴露 local_chat_limits：
  - max_wall_s
  - stall_s
  - max_concurrent
- 验收脚本新增 health.lifecycle 检查；
- 版本号 2.11.80 → 2.11.81，缓存标记 2.11.81-lifecycle。

## 验证

super_agent_runtime_check.py 全部 PASS：

- health.lifecycle：max_wall_s=1800，stall_s=120，max_concurrent=2
- worker leases、tickets、metrics、outbox 继续通过
- python -m py_compile server.py/total_store.py/runtime_check PASS
