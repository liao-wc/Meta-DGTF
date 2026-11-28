# App V2.16.131（2026-11-28）

## 稳定性修复
- PowerShell 截图/区域截图 subprocess 缺少 errors=replace，中文输出触发 UnicodeDecodeError。
- _app_err_8765.log 出现 readerthread Traceback，完整检查判红。
- 修复后完整检查 62/0，错误日志为空。

## 兼容
- legacy 0.5B 8772 已退役，App 完整检查不再把 8772 不可达当硬失败。