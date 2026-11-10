# App 2.4.54（2026-11-10，PATCH · HTTP 线程池并发）

## 主题

HTTP 服务器改为 256 工作线程池，1024 同时连接全部完成。

## 改动

- _QuietThreadingHTTPServer 增加 ThreadPoolExecutor(256)。
- process_request 提交到池，不再每连接新建线程。
- server_close 关闭池。
- backlog 保持 256。

## 验证

- 1024 同时连接：1024/1024 PASS（65.41s）
- 512 并发回归
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 恢复 ThreadingMixIn 默认线程；缓存串回退 2.4.53。
