# 低余额续作第4轮：停止路径校验

## 目的

不实际跌破余额，验证 <¥1 自动停止判定。

## 实现

- 新增 autopilot action=balance_policy。
- 支持传入模拟 balance，只做政策判定，不写状态、不调用外部。
- App 2.16.282 / 2.16.283（修正 action 参数）。

## 验证

模拟：
  ¥0.50 → warn=true, stop=true, reason=below_stop。
  ¥1.50 → warn=true, stop=false, reason=below_warn。
  ¥5.00 → warn=false, stop=false, reason=ok。
真实：
  ¥1.28 → warn=true, stop=false。
health warnings=[]。

## 结论

低于¥1自动停止路径可验证，且不会实际消耗余额。