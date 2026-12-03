# 前沿路线 · 第 109 轮：重度退化视觉门控 4/5

## 任务

Submit 按钮裁剪的重度退化变体：
- heavy_blur（半径 3.2）
- occluded（右侧 45% 涂黑）
- lowres（1/4 分辨率放大）
- combined（模糊+变暗）

期望均为 Submit；另加一条 occluded|Cancel 期望 No。

## 结果

heavy_blur|Submit → No ❌（误拒）
occluded|Submit → Yes ✅
lowres|Submit → Yes ✅
combined|Submit → Yes ✅
occluded|Cancel → No ✅

4/5 = 80%（CI 37.6–96.4）

## 真实缺口

- 重模糊下 VLM 误判为 No，视觉门控会拒绝本应允许的点击
- 说明门控需要“低置信度回退”（DOM 文本/重试/放大重截）而不是二值硬门

## 环境

APP 2.16.504
warnings=[]
pending=0
余额 ¥21.31