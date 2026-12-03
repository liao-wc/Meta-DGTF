# 前沿路线 · 第 80 轮：真实站点 HTTP Basic 认证 2/2

## 任务

httpbin：
- 正确凭据 https://user:passwd@httpbin.org/basic-auth/user/passwd
- 错误凭据 https://user:wrong@httpbin.org/basic-auth/user/passwd

## 结果

correct：
- authenticated: true
- user: user
- ok

wrong：
- 响应不含 authenticated: true
- 被拒绝
- ok

2/2 = 100%（CI 34.2–100），耗时 16s 左右

## 修复

benchmark summary 的 browser_auth glob 会误匹配 browser_auth_real：
- 收紧为 browser_auth_2*.json
- 新增 browser_auth_real 行
现在：browser_auth 1/1；browser_auth_real 2/2

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥27.29