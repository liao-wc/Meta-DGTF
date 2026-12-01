# 目标第18轮：必要人工门可见

## 实现

- /api/sa/autonomy/status 增加 human_gates。
- 汇总 owner=user 动作与 Day3 外部发布等不可逆门。
- 小SA 状态条增加“人工门 N”。
- App 2.16.241。

## 实测

- human_gates：
  1. dsh_mcp_restart（high_risk_approval）
  2. day3_publish（irreversible_external_action）
- pending=0，policy=4。
- 可见 UI：自治闭环：pending 0 · 策略 4 · cycle 1 · 自检 95.8 · 人工门 2。
- 测试浏览器已关闭，profile 已删除。

## 结论

- 高风险门被显式列出，不再淹没在普通 pending 中。