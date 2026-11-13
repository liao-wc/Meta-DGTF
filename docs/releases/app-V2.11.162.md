# App V2.11.162 发布说明

日期：2026-11-14
主题：轻量健康接口 /api/ping

## 问题

App 高负载时 /api/health 需要 21s+，全量验收就绪探测容易超时，worktree/team 等 API 请求也出现 read timeout。

## 修复

- 新增 GET /api/ping：
  - 不做组件读数；
  - 直接返回 ok / version / ts；
- full_check 每套验收前就绪探测改用 /api/ping；
- 保留 /api/health 作为完整健康读数。

## 验证

重启后实测：

/api/ping   7.23s（首请求）
/api/health 2.35s

App/DSH 健康恢复可读。

版本号 2.11.161 → 2.11.162，缓存标记 2.11.162-ping。
