# App V2.11.2（2026-11-11，PATCH · 状态灯与人工 shadow 观察期）

## 改动

- 侧边栏状态灯恢复原色：绿/灰/蓝，不再统一蓝色。
- 状态标签保持蓝色，数值隐藏。
- 侧边栏头/底保持 42px 透明。
- 人工回退 shadow 后 30 分钟观察期，auto_mode 不再立即提升。
- 修复 gray_rollback 验收失败。

## 验证

- 状态灯原色：PASS
- 人工 shadow 观察期：PASS
- gray_rollback：PASS
- self_improve：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
