# 低余额续作第2轮：余额政策与安全停止边界

## 实现

- dgtf_app/balance_policy.py：
  <¥2 warn；<¥1 stop；未知余额不阻断。
- autopilot 每轮开始读取余额：
  warn 写入 status，继续本地/免费工作。
  stop 时暂停后台自治（手动 force 可放行）并写守卫反馈。
- autopilot status 暴露 low_balance_warn / low_balance_stop / balance_cny。

## 验证

- 单测 test_balance_policy.py：1 passed。
- App 2.16.281 启动后实际余 ¥1.49：
  low_balance_warn=true，low_balance_stop=false。
- 符合预期：只告警，不停止本地自治。

## 结论

低余额安全边界明确，防止余额跌破¥1后继续自动运行。