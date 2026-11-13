# App V2.11.163 发布说明

日期：2026-11-14
主题：健康读数后台保温，/api/health 非阻塞

## 问题

高负载时 /api/health 每次同步重算，实测 21s+，拖慢 UI 轮询与验收就绪。

## 修复

- /api/health 改为 _app_health_fast：
  - 优先返回缓存；
  - 缓存年龄 >8s 时后台线程异步刷新；
  - 请求不再等待完整计算；
- ?full=1 仍可强制同步完整读数；
- 后台线程每约 8s 保温缓存。

## 验证

重启后连续请求：

health 0: 6.71s（首次）
health 1: 0.20s
health 2: 0.19s

cache_age = 0.1 ~ 0.3s
stale = false

版本号 2.11.162 → 2.11.163，缓存标记 2.11.163-health-warm。
