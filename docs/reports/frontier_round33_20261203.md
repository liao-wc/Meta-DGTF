# 前沿路线 · 第 33 轮：UIA 窗口所有权 + 测试窗口清理

## 前沿检索

- computer-use 应在隔离/受控环境运行；
- 不能直接操作用户已有窗口；
- 结论：窗口必须有“所有权”才能关闭/自动化。

## 新能力

- desktop_uia_open：打开应用并记录 HWND 所有权
- uia_close：
  - 只关闭自己打开的窗口（HWND 匹配）
  - 外部窗口返回 window_not_owned
  - 关闭后移除所有权记录
- 工具数 45

## 验证

- 外部 Calculator：REFUSE window_not_owned，窗口仍在 ✅
- owned Calculator：open → 1+1= → 显示 2 → close → 无残留 ✅
- 用户 Notepad：不操作（安全边界）

## 测试窗口清理

- 关闭 desktop_ocr_demo.txt - Notepad（PID 9372）
- 删除 tmp 测试图片/日志
- desktop_allow.json → click_enabled=false
- uia_owned_windows.json → {}
- 当前窗口仅：任务栏 / Edge / DSH 文档 / Program Manager

## 环境

APP 2.16.478
warnings=[]
pending=0
余额 ¥11.43