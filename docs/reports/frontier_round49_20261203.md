# 前沿路线 · 第 49 轮：登录态 + 新标签页任务 1/1

## 前沿检索

- 多标签/真实登录态是 Web agent 的关键能力；
- WebSP-Eval 等使用持久浏览器 profile；
- 结论：先给 browser_sequence 加标签切换。

## 新能力

browser_sequence 新增：
- switch_tab(index)
- open_tab(url)
- close_tab

## 任务

Fixture：
- index.html：输入 user/pass，校验 SA_AGENT/secret，写 localStorage，跳 home
- home.html：显示 WELCOME:SA_AGENT，点击 Open Details 开新标签
- details.html：显示 DETAIL:SA_AGENT

Sequence：
type #user / #pass → click #submit → wait → click #newtab
→ wait → switch_tab 1 → wait

## 结果

- ok=true，15.2s
- URL details.html?name=SA_AGENT
- 文本 DETAIL:SA_AGENT
- http server 已关闭

browser_auth：1/1 = 100%（CI 20.7–100）

## 环境

APP 2.16.485
warnings=[]
pending=0
余额 ¥7.36