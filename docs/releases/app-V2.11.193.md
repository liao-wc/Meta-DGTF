# App V2.11.193 发布说明

日期：2026-11-14
主题：审计归档保留策略可观测

## 改动

新增配置：

dgtf_memory/audit_retention.json

默认：

enabled=false
days=30
max_archives=5
note=默认不自动删除归档；需用户确认后再启用

新增只读 API：

GET /api/super_agent/audit/retention

返回：

- config
- archives
- archive_count
- archive_bytes

不触发删除。

## 验证

audit_retention：

audit_retention.ok        PASS
audit_retention.config    PASS
audit_retention.archives  PASS

实测：

archive_count = 2
archive_bytes = 291.5MB

门禁新增 audit_retention，扩为 32 套。

版本号 2.11.192 → 2.11.193，缓存标记 2.11.193-audit-retention。
