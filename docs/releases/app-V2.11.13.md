# App V2.11.13（2026-11-11，PATCH · Worker 存活检测）

## 改动

- Windows 下 worker 存活检测改用 ctypes OpenProcess。
- 修复实际 worker 存在但控制面显示执行器 0。
- worker 每轮刷新 pidfile。

## 验证

- /api/agent/workers：slot0 pid=26724 alive=True
- workers_alive=1
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
