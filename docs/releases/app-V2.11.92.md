# App V2.11.92 发布说明

日期：2026-11-13
主题：Outbox Webhook 通道端到端

## 改动

- 新增 POST /api/super_agent/outbox/channels：
  - 校验 file/webhook 通道；
  - webhook URL 必须 http/https；
  - 最多 10 个通道、名称不可重复；
  - 原子写入 outbox_channels.json。
- /api/super_agent/unified/run 启动时确保 watchdog/outbox 调度线程已启动；
- 新增 scripts/super_agent_outbox_webhook_check.py：
  - 本地 mock HTTP receiver；
  - 配置 webhook 通道；
  - 提交任务；
  - 验证 webhook 收到 result；
  - 验证 outbox status=sent 且 delivery_result 含 file+mock。
- 版本号 2.11.91 → 2.11.92，缓存标记 2.11.92-webhook-e2e。

## 验证

super_agent_outbox_webhook_check.py 全部 PASS：

- channels.saved
- run.done
- webhook.received（received=2）
- webhook.payload ticket_id/kind/channel 正确
- outbox.sent attempts=1，delivery_result 含 file 与 mock 200

super_agent_runtime_check.py 继续全部 PASS
