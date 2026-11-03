# App V2.1.24 发布说明

发布日期：2026-11-03

上一版：App 2.1.23

## 主题

App 启动时自动恢复 DSH 守护。

## 改动

- server main 启动完成后读取 dgtf_memory/dsh_guard.json。
- 若 enabled=true，则调用 _dsh_guard_ensure() 自动恢复守护线程。
- 不自动启用独立的 Autopilot 常驻线程；Autopilot 联动仍只在 DSH 守卫 tick 时调用安全修复工作流。
- 启动日志新增「DSH 守护：已恢复（enabled）」或「未启用」。

## 验证

- App 重启后守护线程 running=true。
- /api/dsh/guard 显示 enabled/thread_running/autofix 字段。
- App 全方位检查、selftest、版本一致性、fast_gate。

## 静态缓存

2.1.24-guardboot
