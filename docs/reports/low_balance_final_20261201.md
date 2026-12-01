# 低余额续作 — 最终验收（按闭环完成停止）

时间：2026-12-01 15:47（Asia/Shanghai）

## 停止条件

- 余额 ¥1.08，已进入 warn 区间并接近 ¥1 stop 阈值。
- 动态学习闭环已建立并通过本地自检，按“闭环完成”停止，避免跌破阈值。

## 系统验收

- App 2.16.283，health warnings=[]。
- 执行链路 effective=12/12，active=12/12；native=11（DSH MCP 外部不可用，effective 兜底）。
- 全量审计：65 项，0 fail。
- 项目覆盖：20/21，external_blocked=[dsh_mcp]，actionable_ratio=1.0。
- pending=0，policy_holds=4；human gate=1，external gate=2。

## 低余额保护

- balance<¥2：warn；balance<¥1：stop。
- 当前：warn=true，stop=false，balance=¥1.08。
- 模拟 ¥0.50 → stop=true；¥1.50 → warn only；¥5.00 → ok。
- low_balance 下 backend plan 过滤 COST_PAID。

## 学习闭环

- 失败教训：7 条，全部 validated。
- 技能库：23 条，active14 / candidate4。
- 检索：total24，hit_ratio=1.0，relevant_ratio=1.0。
- 学习闭环自检：ok=true，7/7 步通过。
- 教训提示本地 A/B：7/7 注入，7/7 含修复步骤，平均 +543.9 字符。

## 闭环路径

真实失败 → 结构化教训 → 技能候选 → 验证晋升 →
决策提示检索 → 复发监测/降级 → autopilot 周期更新

## 外部/后续

- dsh_mcp 插件版本不兼容，仍是外部阻塞。
- 余额 ¥1.08，继续运行前建议充值；低于 ¥1 时后台自治会自动停止。

## 结论

低余额动态学习闭环完成，标记目标完成。