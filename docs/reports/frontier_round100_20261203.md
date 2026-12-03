# 前沿路线 · 第 100 轮：真实站点文本回退 1/1

## 任务

saucedemo：
- 用不存在的选择器 #does-not-exist + text_contains 定位
- 先找 "Add to cart"，点击
- 再找 "Remove"，确认状态变化

## 结果

- probe text:Add to cart → button 160x34 displayed
- click 通过文本回退
- probe text:Remove → button 160x34 displayed
- URL inventory.html
- 1/1 = 100%（CI 20.7–100）

## 修复

benchmark summary 的 text_relocate glob 会误匹配 text_relocate_real：
- 收紧为 text_relocate_2*.json
- 新增 text_relocate_real 行
现在两行独立

## 环境

APP 2.16.500
warnings=[]
pending=0
余额 ¥22.31