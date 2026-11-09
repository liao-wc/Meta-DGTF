# App 2.4.48（2026-11-10，PATCH · 终端空闲清理）

## 主题

持久终端会话空闲 30 分钟后自动关闭。

## 改动

- IDLE_SECONDS=1800。
- 后台每 60s cleanup_once。
- read/send 刷新 last。
- 会话满仍自动淘汰最旧。

## 验证

- 空闲清理单元 PASS（cleaned=1）
- 持久终端 UI E2E PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 cleanup 线程；缓存串回退 2.4.47。
