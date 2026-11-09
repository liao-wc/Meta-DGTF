# App 2.4.41（2026-11-10，PATCH · 定时任务错误文本）

## 主题

定时任务失败时记录子进程 stderr，便于定位。

## 改动

- 子进程 stderr 写 <run>.err。
- 失败时 last_error = status 或 stderr 尾部或 no_done_event。
- 成功时 last_error 为空。

## 验证

- 无效后端失败 last_error 非空 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 恢复 stderr=DEVNULL；缓存串回退 2.4.40。
