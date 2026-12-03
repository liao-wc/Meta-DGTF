# 前沿路线 · 第 50 轮：持久 profile 登录态 1/1

## 前沿检索

- Navvi：持久浏览器 persona/profile，避免每次重新登录；
- WebSP-Eval：持久 Chrome profile；
- 结论：browser_sequence 需要 profile_dir。

## 新能力

browser_sequence(url, steps, profile_dir="")
- profile_dir 透传 Edge --user-data-dir
- 同一 profile 跨浏览器进程保留 localStorage/cookies
- http server 已关闭，profile 目录测试后清理

## 任务

1. 打开 index.html，输入 SA_AGENT/secret，登录 → home
2. 关闭浏览器
3. 用同一 profile 重新打开 home.html
4. 期望仍显示 WELCOME:SA_AGENT

结果：
- first_text: WELCOME:SA_AGENT
- second_text: WELCOME:SA_AGENT
- 19.4s
- 1/1 = 100%

## 环境

APP 2.16.486
warnings=[]
pending=0
余额 ¥7.25