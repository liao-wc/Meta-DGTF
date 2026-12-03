# 前沿路线 · 第 53 轮：真实公网站点表单任务 1/1

## 目标

- 之前浏览器任务都是本地 fixture；
- 本轮用真实公网站点 httpbin.org 做表单填写→提交→响应校验。

## 任务

URL：https://httpbin.org/forms/post
步骤：
- type input[name=custname] = SA_AGENT
- type input[name=custemail] = sa@example.com
- type textarea[name=comments] = real-site-test
- click button
- wait 2s

校验响应 JSON 的 form 字段：
- custname = SA_AGENT
- custemail = sa@example.com
- comments = real-site-test

## 结果

- ok=true
- 13.2s
- URL https://httpbin.org/post
- 响应 form 字段全部命中
- browser_real_site：1/1 = 100%（CI 20.7–100）

## 环境

APP 2.16.486
warnings=[]
pending=0
余额 ¥6.39