# App V2.16.63（2026-11-24）

## Win32 SendMessage 稳定性修复
- control_practice 从固定等待 3.5s 改为最多 9s 轮询等待测试窗口，避免高负载下窗口启动慢导致误报失败。
- 重测通过：找到窗口 → 枚举 WindowsForms EDIT 子控件 → WM_SETTEXT → WM_GETTEXT 回读 → WM_CLOSE。