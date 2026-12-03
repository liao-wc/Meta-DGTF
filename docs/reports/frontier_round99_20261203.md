# 前沿路线 · 第 99 轮：文本回退重定位 1/1

## 新能力

probe/click 支持 text_contains：
- 选择器失效时，按可见文本查找元素
- 优先 button/a，再任意元素
- 仅选择 displayed 元素

## 评测

fixture：按钮点击后 id 从 #btn 变为 #btn-remove，文本 Add to cart → Remove → Added

步骤：
1. click #btn（id 变化）
2. probe selectors ["#btn"] + text_contains "Remove"
   → 通过文本找到 button Remove（selector=text:Remove）
3. click selectors ["#btn"] + text_contains "Remove"
   → 通过文本点击，按钮变 Added
4. probe #btn-remove + text_contains "Added"
   → 找到 Added

结果：1/1 = 100%（CI 20.7–100）

## 发布

APP 2.16.500
warnings=[]
pending=0
余额 ¥22.41

## 下一步

- P3：真实站点文本回退
- P2：更多真实 issue
- P5：长任务多步