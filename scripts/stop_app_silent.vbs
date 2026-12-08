' 2026-12-09：静默关闭 App（含全部后台服务）（不弹任何控制台窗口）。
' 双击本文件即可；由 wscript.exe 执行，窗口样式 0 = 隐藏。
' 需要看到进度时改用 scripts\stop_app.cmd。
Option Explicit
Dim sh, root, ps1, cmd
Set sh = CreateObject("WScript.Shell")
root = "D:\Meta-DGTF-道生三阶模型"
ps1 = root & "\scripts\start_app.ps1"
sh.CurrentDirectory = root
cmd = "powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -Command ""& '" & ps1 & "' -Stop"""
sh.Run cmd, 0, False
