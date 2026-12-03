# 前沿路线 · 第 65 轮：浏览器会话一体化 1/1

## 目标（零付费）

登录 → 新标签页 → 关闭浏览器 → 用同一 profile 重启，验证登录态仍保持。

## Fixture

scripts/fixtures/web_task/auth/
- index.html 登录 SA_AGENT/secret → home
- home.html → Open Details 新标签
- details.html → DETAIL:SA_AGENT

## 流程

Phase 1（profile_dir）：
type #user/#pass → click submit → wait → click #newtab
→ wait → switch_tab 1

Phase 2（同 profile 新浏览器）：
open home.html → wait

## 结果

- phase1: DETAIL:SA_AGENT
- phase2: WELCOME:SA_AGENT
- ok=true，27.8s
- profile 目录测试后清理
- browser_session：1/1 = 100%（CI 20.7–100）

## 预算

余额 ¥1.55，本轮零付费（仅本地浏览器/HTTP server）

## 环境

APP 2.16.489
warnings=[]
pending=0
余额 ¥1.55