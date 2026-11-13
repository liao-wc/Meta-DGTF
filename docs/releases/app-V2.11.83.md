# App V2.11.83 发布说明

日期：2026-11-13
主题：Outbox 外部投递通道（文件/Webhook）

## 改动

- Outbox 新增投递通道抽象：
  - file：写入 dgtf_memory/agent_console/outbox_delivery.jsonl
  - webhook：可配置 URL，POST JSON
- Outbox 表新增：
  - channel
  - delivery_result
- 投递成功后记录各通道结果；
- 任意通道失败会进入 Outbox 指数退避重试；
- 新增接口：
  - GET /api/super_agent/outbox/channels
- 验收脚本新增：
  - outbox.channel_file
  - outbox.file_delivery
- 版本号 2.11.82 → 2.11.83，缓存标记 2.11.83-outbox-channels。

## 验证

super_agent_runtime_check.py 全部 PASS：

- outbox.result status=sent
- delivery_result 包含 file 通道成功
- outbox_delivery.jsonl 已生成
- outbox.channel_file 通过
- outbox.file_delivery 通过
- Mandate/Ticket/Metrics/Worker 租约继续通过
