# 前沿路线 · 第 85 轮：真实站点多步购物车 1/1

## 任务

saucedemo：
1. 登录 standard_user/secret_sauce
2. 加入 Sauce Labs Backpack
3. 打开购物车
4. 验证购物车包含商品与 Checkout

## 结果

- ok=true
- 15.9s
- 页面含 Sauce Labs Backpack / Your Cart / Checkout
- browser_real_cart：1/1 = 100%（CI 20.7–100）

## 修复

- 脚本 print 在 GBK 控制台遇 © 字符崩溃（结果已保存）
- 已加 stdout UTF-8 reconfigure

## 说明

- 第一次尝试 pytest-5221 失败：旧 pytest 5.x 依赖 Python3.13 已移除的 imp
- 改用真实站点多步任务，验证登录→加购→购物车链路

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥25.32