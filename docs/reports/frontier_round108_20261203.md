# 前沿路线 · 第 108 轮：视觉门控压力测试 7/7

## 用例

按钮裁剪变体：
- normal / dark(0.45) / blur(1.6) / left_half
- Submit 与 Cancel 裁剪

问题：Does this element show or match: <期望>? yes/no

## 结果

submit_normal|Submit → Yes ✅
submit_dark|Submit → Yes ✅
submit_blur|Submit → Yes ✅
submit_left_half|Submit → Yes ✅
cancel_normal|Cancel → Yes ✅
submit_normal|Cancel → No ✅
cancel_normal|Submit → No ✅

7/7 = 100%（CI 64.6–100），单例约 9–11s

## 局限（诚实）

- 样本仅 7 个，不是统计显著误判率
- 扰动是合成变暗/模糊/半裁剪，非真实遮挡/反光/低分辨率
- 未测对抗样本与多语言

## 环境

APP 2.16.504
warnings=[]
pending=0
余额 ¥21.41