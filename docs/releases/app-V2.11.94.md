# App V2.11.94 发布说明

日期：2026-11-13
主题：飞书 Source 入站与出站

## 改动

### 入站

Source webhook 解析 Feishu event：

- event.sender.sender_id.open_id
- event.message.chat_id
- event.message.message_id
- event.message.content JSON -> text

source_context 保存 chat_id/message_id/actor。

### 出站

Outbox 新增 feishu 通道：

name=feishu
type=feishu
webhook_url=https://open.feishu.cn/open-apis/bot/v2/hook/...

发送 msg_type=text，content.text 为结果。

并校验 Feishu 返回 code/StatusCode，0 为成功。

### 验收

新增：

- scripts/super_agent_feishu_outbound_check.py
- 本地 mock Feishu webhook
- source.ticket / source.context
- feishu.received / feishu.payload
- outbox.sent delivery_result feishu code=0

版本号 2.11.93 → 2.11.94，缓存标记 2.11.94-feishu-outbound。

## 验证

super_agent_feishu_outbound_check.py 全部 PASS：

- source.context: chat_id=chat-1, message_id=om-1, actor=ou_tester
- feishu.received
- feishu.payload: msg_type=text, content.text=你好！我在...
- outbox.sent: delivery_result 包含 feishu 200/code=0

super_agent_runtime_check.py 全部 PASS
