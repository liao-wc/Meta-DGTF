# 前沿路线 · 第 107 轮：真实站点视觉门控 2/2

## 任务

saucedemo 登录按钮：
- expectation "Login" → 应通过并点击
- expectation "Cancel" → 应拒绝且不点击

## 结果

positive：
- VLM "Yes."
- gate=accepted，clicked=true
- 页面出现 "Epic sadface: Username is required"
  （证明点击已提交表单）

negative：
- VLM "No."
- gate=rejected，clicked=false
- 不提交

visual_gate_real：2/2 = 100%（CI 34.2–100）

## 修复

benchmark summary 的 visual_gate glob 会误匹配 real：
- 收紧 visual_gate_2*.json
- 新增 visual_gate_real 行

## 环境

APP 2.16.504
warnings=[]
pending=0
余额 ¥21.50