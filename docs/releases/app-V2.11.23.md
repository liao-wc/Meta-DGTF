# App V2.11.23（2026-11-12）

## 主题

CSP 合规修复与巡检 UI 回归恢复。

## 改动

- 将 index.html 顶部主题启动内联脚本外置为 /static/theme-boot.js，修复 CSP (script-src 'self') 阻断。
- 更新静态资源缓存串为 2.11.23-status-top-34。
- 巡检 UI 自动化适配当前 DSH 模式入口与初始化状态。

## 验证

- ui_automation_check.py 通过
- app_version_check.py 通过
- app_full_check.py 通过
- file_integrity_check.py 通过
