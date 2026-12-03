# 前沿路线 · 第 118 轮：复合标签解析 5/5

## 新能力

_coord_map 保留复合标签短语：
- 旧实现取末词（"Sauce Labs Bike Light" → "light"）
- 新实现去文件前缀（png/buttons/图片）与填充后缀（center/坐标）
  后保留完整短语
- 标签正则上限 24→60 字符，避免截断

## 评测

复合标签用例：
1. Sauce Labs Bike Light 正确坐标 → ok
2. Bike Light 用 Backpack 坐标 → mismatch
3. Sauce Labs Backpack 正确坐标 → ok
4. Product Button A 正确 → ok
5. Product Button B 未在证据 → unknown_label

5/5 = 100%（CI 56.6–100）

## 回归

原自由文本 8 例仍 8/8。

## 发布

APP 2.16.514
warnings=[]
pending=0
余额 ¥19.31

## 限制

- 前缀过滤依赖固定词表
- 标签大小写/连字符仍未归一化
- 仍不解析 bbox w/h