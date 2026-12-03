# 前沿路线 · 第 117 轮：自由文本坐标解析 8/8

## 新能力

_coord_map 扩展格式：
- Submit 的中心是 (x,y)
- Cancel 坐标为 (x,y)
- Submit is at (x,y)
- Submit: (x,y) / Submit=(x,y)

标签规范化：去 center/中心/坐标/位置/is/at/= 后缀，取末词。

## 评测

1. Submit/Cancel 坐标正确 → ok
2. 坐标互换 → coord_mismatch
3. 只报 Submit → ok
4. Delete 未在证据 → unknown_label
5. 中文“提交”未在证据 → unknown_label
6. Submit 的中心是 → ok
7. Cancel 坐标为 → ok
8. Submit is at → ok

8/8 = 100%（CI 67.6–100）

## 发布

守卫发布 2.16.513：
APP 2.16.513，warnings=[]，pending=0，余额 ¥19.45

## 限制

- 仅解析“标签 + (x,y)”结构
- 标签仍取末词，复合名称（"Sauce Labs Bike Light"）可能误取 "light"
- 未覆盖 bbox w/h 与单位换算