# SA 真实桌面操作闭环（2026-11-28）

## 目标

SA 打开记事本 → 聚焦 → 键盘输入 → 截图 → OCR 验证。

## 修复的两个真实问题

1. **focus_window 不验证前台**
   - 原实现只调用 activate() 就返回 ok。
   - 键盘输入可能落到其他窗口。
   - 修复：激活后轮询确认 active title；失败走 Win32 SetForegroundWindow/SwitchToThisWindow 再确认。

2. **type_text 丢失/改写下划线和大写**
   - typewrite 受 Windows 输入法/键盘布局影响。
   - 修复：所有文本优先走剪贴板粘贴。

## 实测

```text
窗口：sa_desktop_blank.txt - Notepad
focus：ok=true, active=true
type：ok=true, chars=13, method=clipboard
截图：docs/reports/sa_desktop_20261128.png
OCR：contains SA_DESKTOP_OK = true
OCR 上下文：SA_DESKTOP_OK
行 1, 列 14，13 个字符
```

## 意义

SA 的“眼睛+手”链路在本机实机打通：

```text
启动程序 → 精准聚焦 → 键盘输入 → 截屏 → OCR 自验证
```
