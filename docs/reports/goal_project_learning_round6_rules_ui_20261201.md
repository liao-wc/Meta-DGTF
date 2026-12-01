# 新目标第6轮：规则库可观测

## 实现

- autonomy status 增加 learning_rules.total/active 与 last_apply_rules。
- 小SA 状态条显示 active 规则数。
- App 2.16.249。

## 实测

- learning_rules：total=1，active=1。
- last_apply_rules 有值。
- 可见 UI：自治闭环：pending 0 · 策略 4 · cycle 0 · 自检 95.8 · 人工门 1 · 外部门 2 · 规则 1。
- health warnings=[]。
- 测试浏览器已关闭。

## 状态

- 规则库进入 UI/API 可观测层。