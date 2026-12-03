# 前沿路线 · 第 103 轮：上下文消歧 1/1

## 新能力

probe/click 支持 container_text：
- 在“包含该文本的最小祖先容器”内找目标按钮
- JS 遍历祖先，按 innerText 长度选最小容器
- 仅选 displayed 元素

## 评测

saucedemo 6 个 Add to cart：
- click container_text="Sauce Labs Bike Light" text_contains="Add to cart"
- probe container_text="Sauce Labs Bike Light" text_contains="Remove"
  → id=remove-sauce-labs-bike-light
- probe container_text="Sauce Labs Backpack" text_contains="Add to cart"
  → id=add-to-cart-sauce-labs-backpack
- 1/1 = 100%（CI 20.7–100）

## 过程（诚实）

1. 初版 XPath 祖先包含 body，选错第一个按钮
2. 改 JS 最小祖先容器：仍先走 text_contains，选错
3. 改为 container_text 优先：正确
4. 断言 id 子串写错，修正后通过

## 发布

APP 2.16.502
warnings=[]
pending=0
余额 ¥21.94

## 下一步

- P3：真实站点上下文+视觉联合
- P2：更多真实 issue
- P5：长任务多步