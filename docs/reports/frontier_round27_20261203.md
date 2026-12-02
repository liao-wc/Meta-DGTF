# 前沿路线 · 第 27 轮：本地视觉 grounding 修复 5/5

## 问题

- Cancel bbox 过大，中心偏离 → 4/5
- Qwen2.5-VL 警告：grounding 需 --image-min-tokens 1024

## 修复

- describe 保持普通图像 token
- ground 调用加 --image-min-tokens 1024
- prompt 改为官方格式 {"bbox_2d":[x1,y1,x2,y2],"label":...}

## 结果

- read_text        23.9s ✅
- ground_Submit    71.6s ✅
- ground_Cancel    70.7s ✅
- buttons_semantic 35.8s ✅
- shapes           23.8s ✅
- 5/5 = 100%（CI 56.6–100）

说明：受控简单图；Cancel bbox 仍偏大但中心命中；grounding 单次约 70s。

## 环境

APP 2.16.473
warnings=[]
pending=0
余额 ¥13.71