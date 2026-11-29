# 桌面原生直接控制（UI Automation / 进程 / MCP）（2026-11-29）

## 新增工具（sa-desktop MCP，11 → 16）
```text
desktop_ui_tree       读取窗口控件树（UIA，不截屏）
desktop_ui_get_text   直接读取控件 ValuePattern/TextPattern
desktop_ui_set_text   直接设置控件文本（ValuePattern，失败回退 SendKeys）
desktop_ui_click      直接 Invoke/Click 控件
desktop_process       原生进程列表/启动/停止
```

## 实机验证（Notepad）
```text
打开真实 Notepad 文件 mcp_uia_accept.txt
UI tree：49 个控件，含 DocumentControl / RichEditD2DPT
读取：UIA_ACCEPT_ORIGINAL
直接设值：method=ValuePattern → UIA_ACCEPT_OK
再次读取：UIA_ACCEPT_OK
Ctrl+S 保存后磁盘：UIA_ACCEPT_OK
```

## 外部 MCP 边界验证
```text
外部独立 MCP 客户端调用同一组工具：
  external tools：16
  app_desktop：20（工具+资源计数）
  desktop_chain：ok
  desktop_uia：ok，tree_count=49，set_method=ValuePattern
整套 mcp_acceptance_suite：ok=true
```

## 控制层级（不是只靠截屏）
```text
1. 原生 API：UI Automation 控件树 / ValuePattern / InvokePattern
2. 原生输入：SendInput 热键/文本（desktop_hotkey/type）
3. 进程/应用：psutil + Popen + os.startfile
4. 浏览器：MCP browser-use（DOM/点击/填表/多标签/CDP式受控标签）
5. shell/COM/命令行：desktop_shell、http、文件系统
6. 截屏+OCR：只作为兜底和视觉验收，不再是主控制路径
```

## 说明
```text
UIA 直接读写控件文本，不依赖截屏坐标；
对 Win32/WinUI/UWP 常规控件有效；
自绘/Canvas 类控件仍可能回退到坐标/OCR。
```