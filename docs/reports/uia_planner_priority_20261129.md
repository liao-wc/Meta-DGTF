# UIA 直接控制进入自主规划（Round 67，2026-11-29）

## 规划层改动
```text
1. 动作规划提示：Windows 控件优先 mcp_call sa-desktop.desktop_ui_*，
   截屏只作为 UIA 不可用时回退。
2. 新增 UIA 快路径：
   读取窗口 X 的控件 → desktop_ui_tree
   读取窗口 X 的文本 → desktop_ui_get_text
   设置窗口 X 的文本为 Y → desktop_ui_set_text
   点击窗口 X 的 Y → desktop_ui_click
3. mcp_call 分类：ui_tree/get_text/process list 为 read；
   set_text/click 为 interactive。
```

## 实机自主目标
```text
R67UIA设置2：
  status done，attempts 1，arm=mcp
  desktop_ui_set_text，method=ValuePattern
R67UIA读取2：
  status done，attempts 1，arm=mcp
  desktop_ui_get_text，text=UIA_GOAL_OK
```

## 意义
```text
SA 在自主循环里会直接选 UIA 控件控制，
不是先截屏再 OCR 再点坐标；
ValuePattern 写入/读取均可机器核验。
```

## 边界
```text
自绘 Canvas/游戏/部分 Electron 仍可能回退坐标/OCR；
管理员权限应用受 UIPI 限制。
```