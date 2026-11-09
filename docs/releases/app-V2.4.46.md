# App 2.4.46（2026-11-10，PATCH · 定时异常徽标）

## 主题

「定时」按钮显示异常任务数。

## 改动

- 启动时与每 30s 拉取 schedules。
- last_error 或 last_status != done 计入异常。
- 按钮文字：定时⚠N；无异常恢复「定时」。
- 不新增后端接口。

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 refreshDgtfScheduleBadge；缓存串回退 2.4.45。
