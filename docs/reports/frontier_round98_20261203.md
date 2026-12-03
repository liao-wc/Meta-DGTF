# 前沿路线 · 第 98 轮：点击后重探测闭环 1/1

## 任务

saucedemo：
1. 登录
2. probe 加购按钮（Add to cart）
3. click 加购
4. 重 probe 同一按钮
5. 打开购物车并验证

## 结果

- before probe: button "Add to cart" 160x34
- click 后 DOM 变化：按钮 id 从 add-to-cart… 变为 remove-…
- after probe: button "Remove" 160x34
- 最终购物车含 Sauce Labs Backpack / Checkout
- 1/1 = 100%（CI 20.7–100）

## 诚实记录

- 前两次失败：第二次 probe 仍用旧 id，必然 probe_not_found
- 定位为 DOM 状态变化，不是工具缺陷
- 改用新 id 后通过

## 环境

APP 2.16.499
warnings=[]
pending=0
余额 ¥22.48