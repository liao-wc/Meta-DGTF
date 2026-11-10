# App 2.4.92（2026-11-10，PATCH · V2详情时间线）

## 主题

V2 主链详情显示 trace 时间线。

## 改动

- 「V2详情」显示最近 12 条 phase/type
- 仍只读 runs/v2main/<id>.json

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除时间线；缓存串回退 2.4.91。
