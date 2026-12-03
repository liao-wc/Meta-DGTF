# 前沿路线 · 第 76 轮：真实站点 probe→submit 1/1

## 任务

httpbin 表单：
1) browser_probe 探测 button
2) browser_sequence 填写 custname/custemail 并提交
3) 校验响应 form 字段

## 结果

- probe：tag=button，text="Submit order"，displayed=true，rect 92x21
- submit：URL https://httpbin.org/post
- 响应 form：custname=SA_AGENT，custemail=sa@example.com
- ok=true，18.7s
- browser_probe_real：1/1 = 100%（CI 20.7–100）

## 修复

benchmark summary glob 误把 browser_probe_real 当作本地 browser_probe：
- browser_probe 行原显示 1/1（实际 2/2）
- 改为匹配 browser_probe_2*.json
- 现在：browser_probe 2/2，browser_probe_real 1/1

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥28.67