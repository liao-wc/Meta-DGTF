# App V2.11.78 发布说明

日期：2026-11-13
主题：Outbox 投递执行器与失败重试

## 改动

- 新增 sa-outbox 后台线程，每 2 秒处理 pending Outbox；
- 投递流程：
  1. 读取 pending 且 next_at 到期的记录；
  2. 校验 ticket 是否存在；
  3. 写 app_records 投递回执；
  4. 成功标记 sent + delivered_at。
- 失败重试：
  - 指数退避 2^attempts，上限 60 秒；
  - 最多 5 次；
  - 超过上限标记 failed 并记录 last_error。
- 移除状态接口直接标记 sent 的旧逻辑，改由 Outbox 执行器确认；
- 版本号 2.11.77 → 2.11.78，缓存标记 2.11.78-outbox-dispatch。

## 验证

super_agent_runtime_check.py 全部 PASS：

- outbox.result status=sent
- attempts=1
- delivered_at 已写入
- total_store outbox_pending=0

指数退避测试：

- 缺失 ticket 的记录进入 retry
- status=pending
- attempts=1
- last_error=ticket_missing
