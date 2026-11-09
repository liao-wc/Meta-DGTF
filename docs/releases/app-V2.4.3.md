# App 2.4.3（2026-11-10，PATCH · 并发监听队列）

## 主题

修复 App 在 64 并发流式会话下的连接拒绝问题。

## 改动

- _QuietThreadingHTTPServer.request_queue_size = 256。
- 64 会话并发由 61/64 提升到 64/64。
- 并发测试脚本支持 2-64 会话。
- 记录墙钟 / RSS / CPU 资源数据。

## 验证

- 64 会话并发 64/64 PASS（wall 4.722s）
- 32 会话 32/32 PASS（wall 2.215s / RSS 166.6MB / CPU 0.64s）
- App 版本一致性 PASS
- App 全量检查 PASS
- Super Agent E2E 8/8 PASS
- Agent 测试 92 PASS

## 回滚

- 恢复 request_queue_size 默认值 5；缓存串回退 2.4.2。
