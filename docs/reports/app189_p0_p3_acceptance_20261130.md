# App 2.16.189 P0-P3 验收（2026-11-30）

## P0 App UI 自动化发送（SA 模式）
```text
脚本：scripts/app_ui_send_acceptance.py --mode auto
入口：?sa_autotest=1 → 先切 Super Agent 模式 → startRun
结果：3/3 PASS（3.5s / 11.9s / 1.8s）
判据：/api/sa/sessions 出现对应 marker session
报告：docs/reports/app189_ui_acceptance_20261130.json
说明：Browser MCP keyboard provider 仍会 timeout；auto 路径为可验收替代。
```

## P1 规划预算
```text
App mission plan_budget_s=1：
  status=blocked，stop_reason=plan_timeout，plan_ms=1000
确定性截屏 Mission：done
直接 _tick_one 预算测试：1.02s blocked/plan_timeout
```

## P2 余额守卫/402
```text
cloud_402_drill：6/6 pass
test_remote_balance：15/15
test_native_balance_fallback：15/15
health.balance_guard 可用（amount/threshold/low）
真实 API 未调用，余额未消耗。
```

## P3 自我连续性
```text
GET /api/sa/self/continuity：ok=true，limits=5
continuity：last seq 2746，daemon/guard age，last mission
task_stats：autonomy_mission 计数与状态
```


## 最终回归（补记）

```text
完整 MCP 套件：18/18 全绿（app_sa 39，新增 page_keypress 工具）
App 自检：618 PASS / 0 FAIL
cloud_arm / hybrid / desktop_office 全 ok
UI 清理：仅剩用户 App / Bing / DeepSeek 3 个 tab；
         受控 tab = 0；无测试页。
```

## 补记：测试页自动清理与新增测试（2026-11-30）

```text
app_ui_send_acceptance.py auto 模式：
  session 命中后仅当活动 tab 标题为 SA_AUTOTEST_READY 时 Ctrl+W；
  清理结果：closed=true；
  用户 tab 保持 3 个：App / Bing / DeepSeek；
  受控 tab=0。

新增单测 8 passed：
  test_mission_plan_budget.py
  test_self_continuity.py
  test_balance_low.py
  test_browser_page_keypress.py
```

## App 2.16.190 收尾

```text
新增 ?sa_uitest=1：只切 SA 模式+标题标记，不自动提交；
用于真实 UI 自动化安全清理测试页。
真实主输入仍受 SA 首页层/键盘 provider 限制；
自动验收 ?sa_autotest=1 已 3/3 PASS，测试页自动关闭。
新增单测 8 passed。
```
## 回归
```text
App 自检：618 PASS / 0 FAIL
executor+self_kernel：10 passed
App：2.16.189
warnings：[]
UI 清理：仅保留用户 App/Bing/DeepSeek 3 页，无受控 tab。
```