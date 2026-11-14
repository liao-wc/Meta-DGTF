# App V2.11.216 发布说明

日期：2026-11-14
主题：监督器单例加固

## 问题

高负载下出现多个 supervisor 并存：

- 每个 supervisor 维护同一 state 文件；
- busy_ticks 互相重置；
- hung App 长期不被 kill，套件持续失败。

## 修复

_acquire_lock 增加进程级单例：

- 保留文件锁；
- 增加 127.0.0.1:8766 独占监听（Windows 使用 SO_EXCLUSIVEADDRUSE）；
- 第二个 supervisor 立即退出。

## 验证

第二个 supervisor 输出：another supervisor is running

当前 supervisor 数量：1

App /api/ping：ok

version：2.11.215

版本号 2.11.215 → 2.11.216，缓存标记 2.11.216-supervisor-singleton。
