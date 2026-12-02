# 前沿路线 · 第 8 轮：截图 OCR（视觉→文字）

## 前沿检索

- Eye2byte：WinOCR/EasyOCR + 屏幕元素定位；
- OSWorld 两阶段架构：Grounder（UI-TARS）+ 高层规划；
- 结论：先做截图→OCR 最小多模态，再接 VLM/grounding。

## 新能力

```text
screenshot_ocr：Selenium 截图 + Windows OCR
工具数 31
```

## 阶段评测

```text
打开 selenium web-form
截图 OCR
识别到：Web form / Submit
browser 评测：8/8 = 100%
```

## 真实限制

```text
本机只有中文 OCR 语言包
Latin 识别有噪声（H ELLO）
没有视觉 grounding / 坐标点击
不是完整 VLM
```

## 环境

```text
APP 2.16.453
warnings=[]
pending=0
余额 ¥7.76
```