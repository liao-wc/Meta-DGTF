# 前沿路线 · 第 92 轮：视觉 probe 1/1

## 新能力

browser_probe(..., screenshot=True)：
- 元素 rect 裁剪截图
- 返回 screenshot_path / crop_width / crop_height

## 评测

auth 页面 #submit：
- tag=button，text=Login，rect 49x21
- 裁剪图 49x21 保存成功
- 本地 VLM（llama_mtmd）读图 → "Login"
- ok=true，16.8s
- visual_probe：1/1 = 100%（CI 20.7–100）

## 发布

APP 2.16.496
warnings=[]
pending=0
余额 ¥23.07

## 意义

DOM 探测 + 视觉裁剪打通：可先截图确认元素，再点击。

## 下一步

- P3：真实站点视觉 probe / probe+click 策略
- P2：更多真实 issue
- P5：长任务多步