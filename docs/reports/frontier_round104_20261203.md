# 前沿路线 · 第 104 轮：上下文+视觉联合 1/1

## 新能力

browser_sequence probe 支持 screenshot=True：
- 在上下文容器内定位元素
- 对该元素 rect 裁剪截图
- 返回 screenshot_path / crop_width / crop_height

## 评测

saucedemo：
- container_text="Sauce Labs Bike Light"
- text_contains="Add to cart"
- screenshot=True

结果：
- selector=context:Sauce Labs Bike Light:Add to cart
- id=add-to-cart-sauce-labs-bike-light
- crop 160x34
- 本地 VLM 读图 → "Add to cart"
- 22.6s
- 1/1 = 100%（CI 20.7–100）

## 发布

APP 2.16.503
warnings=[]
pending=0
余额 ¥21.81

## 下一步

- P3：真实站点视觉+上下文点击
- P2：更多真实 issue
- P5：长任务多步