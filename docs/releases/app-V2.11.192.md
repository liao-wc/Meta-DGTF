# App V2.11.192 发布说明

日期：2026-11-14
主题：外部通道配置 CLI

## 改动

新增：

scripts/configure_outbox_channel.py

用途：通过环境变量引用安全配置 GitHub / 飞书通道，不再手改 JSON。

示例：

python scripts/configure_outbox_channel.py \
  --channel github --repo owner/repo --token-env GITHUB_TOKEN

python scripts/configure_outbox_channel.py \
  --channel feishu --webhook-env FEISHU_WEBHOOK_URL --apply

安全：

- 默认 dry-run；
- --apply 才写配置；
- 只接受 env 变量名，不接受密钥值；
- 复用 /api/super_agent/outbox/credentials/configure。

## 验证

github dry-run = ok
feishu dry-run = ok
配置预览正确返回。

真实凭证尚未设置，需用户配置：

GITHUB_TOKEN
FEISHU_WEBHOOK_URL

版本号 2.11.191 → 2.11.192，缓存标记 2.11.192-channel-cli。
