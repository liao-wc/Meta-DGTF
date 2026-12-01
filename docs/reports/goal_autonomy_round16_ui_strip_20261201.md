# 目标第16轮：小SA 面板自治状态条

## 实现

- 小SA 面板新增 #sa-autonomy-strip。
- 调用 /api/sa/autonomy/status，15s刷新。
- 显示 pending / 策略 / autopilot cycle / 自检分。
- 正常态绿色，pending>0 预警色。

## 可见 UI 实测

- 可见 Edge 独立 profile，非无头、非用户标签。
- 打开 Agent → 小SA。
- 状态条实际文本：自治闭环：pending 0 · 策略 4 · cycle 1 · 自检 95.8。
- color=ok。
- 测试浏览器已关闭，profile 已删除。

## 状态

- App 2.16.240；12/12 effective。