# App V2.11.179 发布说明

日期：2026-11-14
主题：外部通道安全配置端点

## 改动

新增：

POST /api/super_agent/outbox/credentials/configure

- 只接受环境变量引用：

  token_env: GITHUB_TOKEN
  webhook_env: FEISHU_WEBHOOK_URL

- 拒绝 inline token / webhook_url，返回 secrets_not_accepted；
- 支持 dry_run，预演配置不写盘；
- 要求 GitHub repo 带 /，env 名合法；
- 保留 file 通道；
- 原子写配置。

## 验证

outbox_configure 验收：

configure.github_dry_run      PASS
configure.no_raw_secret      PASS
configure.feishu_dry_run     PASS
configure.reject_inline_secret PASS
configure.require_repo       PASS

门禁新增 outbox_configure，扩为 28 套。

版本号 2.11.178 → 2.11.179，缓存标记 2.11.179-outbox-configure。
