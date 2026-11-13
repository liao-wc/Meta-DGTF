# App V2.11.88 发布说明

日期：2026-11-13
主题：DSH 流生命周期保护

## 改动

- dsh_stream 每个 step 增加：
  - started_at
  - updated_at
- watchdog 监控 DSH active 流：
  - 取最早 step 的 started_at；
  - 超过默认 1800 秒取消当前 DSH 会话；
  - 可用 DGTF_DSH_STREAM_MAX_WALL_SECONDS 覆盖；
  - 120 秒冷却，避免重复取消。
- health 新增：
  - dsh_stream_limits.max_wall_s
- 验收脚本新增：
  - health.dsh_stream_lifecycle
- 版本号 2.11.87 → 2.11.88，缓存标记 2.11.88-dsh-stream-lifecycle。

## 验证

super_agent_runtime_check.py 全部 PASS：

- health.dsh_stream_lifecycle
- health.lifecycle
- tickets/metrics/leases/mandates/outbox 继续通过
