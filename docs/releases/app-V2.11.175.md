# App V2.11.175 发布说明

日期：2026-11-14
主题：外部通道凭证就绪端点

## 改动

新增：

GET /api/super_agent/outbox/credentials

返回：

- github_configured
- feishu_configured
- 每个通道的 token_env / webhook_env / configured
- 不返回任何 token 或 webhook 值
- note：通过 outbox_channels.json 的 token_env / webhook_env 配置，禁止提交密钥

## 验证

outbox_credentials 验收：

credentials.ok                 PASS
credentials.flags              PASS
credentials.no_secret_fields   PASS
credentials.channels           PASS

实测：

github_configured = false
feishu_configured = false

说明真实 GitHub / 飞书凭证仍未配置，这是当前剩余项。

## 门禁

outbox_credentials 已加入全量门禁，下一轮为 26 套。

版本号 2.11.174 → 2.11.175，缓存标记 2.11.175-outbox-credentials。
