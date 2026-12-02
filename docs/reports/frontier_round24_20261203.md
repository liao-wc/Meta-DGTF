# 前沿路线 · 第 24 轮：UIA 桌面操作 + 测试关闭闭环

## 前沿检索

- Win32 MCP Server：窗口模糊匹配、UI Automation 控件树；
- winapp ui：UIA 检查/操作控件；
- 结论：优先 UIA 控件级操作，而不是坐标猜测。

## 新能力

- desktop_uia_read：读取窗口 UIA 文本
- desktop_uia_type：SendKeys 输入
- desktop_uia_click：按控件名点击
- desktop_uia_close：关闭窗口
- 工具数 44

## 闭环测试（计算器）

- BEFORE 窗口：[]
- 打开 calc.exe
- TYPE "1+1=" → True
- DISPLAY "显示为 2"
- CLOSE → ok=True closed=True
- AFTER 窗口：[]
- 无 CalculatorApp 残留

## 修复

- UIA close 后窗口已销毁，再访问 win.Name 抛 COMError；
- 提前缓存 window name，close 返回正确状态；
- 关闭失败时检查窗口是否仍存在。

## 环境

APP 2.16.471
warnings=[]
pending=0
余额 ¥4.92