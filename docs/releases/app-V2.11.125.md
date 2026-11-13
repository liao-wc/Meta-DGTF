# App V2.11.125 发布说明

日期：2026-11-13
主题：Outbox 通道预检

## 改动

- 新增接口：

GET /api/super_agent/outbox/preflight

- 预检内容：
  - file：父目录存在且可写；
  - webhook/feishu：HEAD 可达性检查，不发送消息；
  - GitHub：GET /repos/{repo} 验证鉴权与仓库；
  - 不返回 token；
- 新增 scripts/super_agent_outbox_preflight_check.py；
- 全量验收加入 outbox_preflight（第 17 套）。

## 验证

preflight 专项：

preflight.ok = true
preflight.file = true
preflight.no_token_leak = true

runtime 专项 PASS。

版本号 2.11.124 → 2.11.125，缓存标记 2.11.125-outbox-preflight。
