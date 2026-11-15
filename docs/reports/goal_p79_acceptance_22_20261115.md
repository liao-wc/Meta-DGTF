# 目标轮 79 · 验收 22/8/1（仅 replay_guard 红），启动事实语料批跑

日期：2026-11-15 14:20（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：79

## 验收刷新

- `final_acceptance.py --skip-service`：**PASS 22 / SKIP 8 / FAIL 1**（此前 20/8/3）。
- process_gate_guard ✅ 已计入并通过；v2_tests 229s ✅；app_selftest 内置 ✅。
- 唯一红：`replay_guard` ⇒ `answered 31 < 80`、`gaps_cleared 0 < 15`、`official 36 < 110`。

## 判断

- 三个阈值是旧语料规模（数百个 fact 包）下的绝对数；当前仅 38 个可重放 fact 包、13 个带缺口包，
  结构性不可达。两条路径：扩大事实语料（web 真跑）或评审把绝对阈值改为按语料比例口径。
- 已启动事实语料批跑（PID 3264）：`--limit 50 --rounds 1 --web on --timeout 1800`，
  state=runs/fact_corpus/state_p79.json，预计数小时；每跑一包同时增加 fact_ok 计数与可重放语料。

## 门禁

**PASS 30 / FAIL 3 / N/A 4**：
- ❌ acceptance（仅 replay_guard）
- ❌ dsh_loop B（最新真跑 quality=unverified）
- ❌ dsh_loop D（pending 提案=2，用户决策域）
