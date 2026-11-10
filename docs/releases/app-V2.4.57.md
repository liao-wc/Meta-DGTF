# App 2.4.57（2026-11-10，PATCH · 复核修复统计）

## 主题

Agent done 事件与 App 统计面板增加 review_repairs。

## 改动

- done 事件带 review_repairs。
- /api/agent/stats 汇总 review_repairs / runs_with_repair。
- App 统计显示「复核修复=N/M次运行」。

## 验证

- 自动修复测试字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除统计字段；缓存串回退 2.4.56。
