# App 2.4.29（2026-11-10，PATCH · 阻断/错误率）

## 主题

统计面板增加 blocked_rate / error_rate。

## 改动

- /api/agent/stats 新增 blocked_rate/error_rate。
- App 显示阻断率、错误率。
- 与 done_rate 一起构成运行质量视图。

## 验证

- stats 阻断/错误率 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除两个率字段；缓存串回退 2.4.28。
