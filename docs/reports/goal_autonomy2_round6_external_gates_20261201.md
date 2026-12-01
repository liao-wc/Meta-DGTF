# 新目标第6轮：外部数据门显式化

## 实现

- autonomy status 增加 external_gates。
- content:day2_real / day3_real 归类 external_platform_data。
- UI 状态条显示人工门与外部门数量。
- App 2.16.244。

## 实测

- external_gates=2：
  gap:content:day2_real / gap:content:day3_real
- human_gates=1：day3_publish。
- pending=0，health=[]。
- 可见 UI：自治闭环：pending 0 · 策略 4 · cycle 1 · 自检 95.8 · 人工门 1 · 外部门 2。
- 测试浏览器已关闭。

## 状态

- 12/12 effective。