# App 2.4.66（2026-11-10，PATCH · 修复成功率）

## 主题

统计自动修复运行中最终通过的比例。

## 改动

- stats：repair_success_runs / repair_failed_runs / repair_success_rate。
- App 显示「修复成功率=N%」，低于 50% 加 ⚠。
- 口径：review_repairs>0 且 status=done 为成功。

## 验证

- stats 字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除成功率统计；缓存串回退 2.4.65。
