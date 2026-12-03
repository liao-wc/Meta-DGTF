# 前沿路线 · 第 93 轮：真实站点视觉 probe 1/1

## 任务

httpbin 表单按钮：
- browser_probe(button, screenshot=True)
- 裁剪元素截图
- 本地 VLM 读按钮文字

## 结果

- tag=button，text="Submit order"
- rect 92x21，crop 92x21
- VLM（llama_mtmd）读图 → "Submit order"
- ok=true，17.0s
- visual_probe_real：1/1 = 100%（CI 20.7–100）

## 修复

benchmark summary 的 visual_probe glob 会误匹配 visual_probe_real：
- 收紧为 visual_probe_2*.json
- 新增 visual_probe_real 行
现在两行独立且正确

## 环境

APP 2.16.496
warnings=[]
pending=0
余额 ¥23.01