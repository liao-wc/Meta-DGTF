# 前沿路线 · 第 119 轮：标签归一化 5/5

## 新能力

_coord_map 标签归一化：
- 小写
- 连字符/下划线 → 空格
- 非字母数字/中文标点 → 空格
- 连续空格折叠
- 标签允许 ! 字符参与解析

## 评测

证据标签：
- "Sauce-Labs-Bike-Light"
- "Sauce_Labs_Backpack"
- "Submit!"

用例：
1. Sauce Labs Bike Light 正确 → ok
2. sauce-labs-bike-light 正确 → ok
3. Sauce Labs Backpack 正确 → ok
4. Submit 正确 → ok
5. Backpack 用 Bike Light 坐标 → mismatch

5/5 = 100%（CI 56.6–100）

## 回归

- 自由文本 8/8
- 复合标签 5/5

## 发布

APP 2.16.515
warnings=[]
pending=0
余额 ¥19.08