# 前沿路线 · 第 79 轮：真实站点持久 Cookie 1/1

## 任务

httpbin：
1) 用 response-headers 设置持久 Cookie（Max-Age=3600）
2) 关闭浏览器
3) 同一 profile 重新打开 /cookies，读取 Cookie

## 过程

- 第一次用 /cookies/set：会话 Cookie，重启后为空（符合浏览器语义）
- 改用 /response-headers Set-Cookie with Max-Age
- phase1 返回 Set-Cookie: session=SA_AGENT; Max-Age=3600
- phase2 返回 cookies: {session: SA_AGENT}

## 结果

- ok=true，17.6s
- browser_cookie_profile：1/1 = 100%（CI 20.7–100）
- profile 目录测试后清理

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥27.54