# 前沿路线 · 第 110 轮：视觉门控低置信度回退 3/3

## 新能力

browser_visual_gate 增加 DOM 文本回退：
- VLM 回答非 Yes（No/含糊）时
- 若元素文本包含期望文本 → accepted_text_fallback
- 否则仍 rejected

## 评测

1. 正常按钮 expectation Continue
   → VLM Yes，gate=accepted，点击
2. CSS blur(4px) 按钮 expectation Continue
   → VLM No，但 DOM 文本回退通过
   → gate=accepted_text_fallback，点击成功
3. CSS blur 按钮 expectation Cancel
   → VLM No，DOM 不含 Cancel → rejected，不点击

3/3 = 100%（CI 43.8–100）

## 意义

修复上一轮“重模糊误拒”：视觉不确定时用 DOM 文本兜底，
同时保留错误期望的拒绝能力。

## 发布

APP 2.16.505
warnings=[]
pending=0
余额 ¥21.20