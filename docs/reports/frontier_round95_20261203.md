# 前沿路线 · 第 95 轮：会话内 probe 动作 1/1

## 问题

browser_probe 每次新开浏览器，无法探测“已登录当前会话”的页面。

## 新能力

browser_sequence 新增 action=probe：
- 同一浏览器会话内查找元素
- 返回 tag/text/rect/displayed/enabled

## 评测

saucedemo：
登录 → probe 加购按钮 → click 加购 → probe 购物车链接 → click 购物车

结果：
- probes[0]: button "Add to cart" 160x34 displayed=true
- probes[1]: a "1" 40x40 displayed=true
- 最终购物车含 Sauce Labs Backpack / Checkout
- 1/1 = 100%（CI 20.7–100）

## 发布

APP 2.16.497
warnings=[]
pending=0
余额 ¥22.85

## 下一步

- P3：多步 probe 失败恢复
- P2：更多真实 issue
- P5：长任务多步