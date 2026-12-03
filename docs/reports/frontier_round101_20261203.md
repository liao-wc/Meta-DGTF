# 前沿路线 · 第 101 轮：重复文本消歧 1/1

## 新能力

probe/click text_contains 支持 index：
- 收集所有 displayed 匹配（button→a→*）
- 按 index 选择第 N 个（越界钳制）
- probe 返回 id / match_count / match_index

## 评测

fixture：3 个按钮 #b1/#b2/#b3 文本均为 "Buy"

步骤：
1. probe selectors ["#missing"] text_contains "Buy" index=2
   → id=b3，match_count=3，match_index=2
2. click 同一条件 index=2
   → 点击 b3
3. 页面状态 clicked:b3

1/1 = 100%（CI 20.7–100）

## 发布

APP 2.16.501
warnings=[]
pending=0
余额 ¥22.17

## 下一步

- P3：真实站点重复文本消歧
- P2：更多真实 issue
- P5：长任务多步