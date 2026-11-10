# App 2.4.65（2026-11-10，PATCH · 修复增量统计）

## 主题

统计面板汇总自动修复字数增量。

## 改动

- done：repair_deltas / repair_delta_sum。
- stats：repair_delta_sum / repair_improved / repair_worsened。
- App 显示「修复字数=+N(提升X/变差Y)」。

## 验证

- Agent 104 PASS
- stats 字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除增量统计；缓存串回退 2.4.64。
