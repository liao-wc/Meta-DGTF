# App 2.4.17（2026-11-10，PATCH · 定时任务安全策略）

## 主题

定时任务默认只允许 dry/read-only，防止无人值守写操作。

## 改动

- add_schedule 增加 allow_unsafe。
- backend != dry 或 permission != read-only 时，默认拒绝。
- API 必须显式 allow_unsafe=true 才可创建非安全任务。
- App 现有入口仍只创建 dry/read-only。

## 验证

- 非安全任务默认拒绝 PASS
- 显式 allow_unsafe 可创建 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 allow_unsafe 校验；缓存串回退 2.4.16。
