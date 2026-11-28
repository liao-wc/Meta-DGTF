# SA 桌面鼠标+键盘闭环（2026-11-28）

## 目标

在可控桌面窗口上验证：

```text
聚焦窗口 → 鼠标点击文本区 → 键盘输入 → 截图 → OCR 验证
```

## 测试窗口

`tmp/desktop_target.py`：

- Tkinter 窗口标题：SA_DESKTOP_TARGET
- 初始文本：READY
- 几何：640x320 at (300,200)

## 实测

```text
focus：ok=true, active=true
click：ok=true (620,360)
type：ok=true, chars=11, method=clipboard
capture：docs/reports/sa_desktop_mouse_20261128.png
OCR：contains SA_MOUSE_OK = true
OCR 文本：READYSA_MOUSE_OK
```

说明：

```text
鼠标点击把光标放入文本区
剪贴板输入准确追加 SA_MOUSE_OK
OCR 自验证通过
```

## 过程发现

Notepad 会话恢复会弹“未保存更改”对话框，干扰自动化。
因此鼠标测试改用独立 Tkinter 目标窗口，避免外部应用状态。
