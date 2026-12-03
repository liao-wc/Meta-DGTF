# 前沿路线 · 第 102 轮：真实站点重复文本消歧 1/1

## 任务

saucedemo 有 6 个 "Add to cart"：
- probe text_contains "Add to cart" index=1
- click 同一 index
- 验证只有第二个商品变为 Remove

## 结果

- before: id=add-to-cart-sauce-labs-bike-light，
  match_count=6，match_index=1，y=339
- after: id=remove-sauce-labs-bike-light，
  match_count=1，y=339（同一按钮）
- remaining: Add to cart 还有 5 个，第一个仍为 backpack
- 1/1 = 100%（CI 20.7–100）

## 修复

benchmark summary glob 会误匹配 text_ambiguous_real：
- text_ambiguous 收紧为 text_ambiguous_2*.json
- 新增 text_ambiguous_real 行

## 环境

APP 2.16.501
warnings=[]
pending=0
余额 ¥22.12