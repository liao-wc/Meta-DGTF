# 前沿路线 · 第 9 轮：OCR 坐标定位点击

## 前沿检索

- Trifuse：OCR 文本锚点 + 注意力 GUI grounding；
- UI-TARS / 火山 GUI Agent：截图 → 纯 grounding 坐标；
- 结论：OCR 词框可作为最小 grounding 锚点。

## 新能力

```text
browser_ocr_click：截图 → OCR 词框 → 坐标点击
工具数 32
```

## 阶段评测

```text
打开 selenium web-form
OCR 找到 Submit 词框
坐标点击 [37.0, 307.0]
结果：Form submitted / Received!
browser 评测：9/9 = 100%
```

## 真实限制

```text
只支持文字可见的控件
依赖中文 OCR 模型，Latin 有噪声
没有通用视觉语义/图标 grounding
```

## 环境

```text
APP 2.16.454
warnings=[]
pending=0
余额 ¥7.61
```