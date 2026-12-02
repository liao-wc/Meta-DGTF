# 前沿路线 · 第 7 轮：浏览器多步操作

## 前沿检索

- browser-use：多步表单填写；
- WebArena：browser/API 混合 agent；
- OSWorld：电脑操作评测。

## 新能力

```text
browser_sequence：一次执行 type/click/wait/scroll/press
```

## 阶段评测

```text
打开 selenium web-form
填写 input[name='my-text']=hello
点击 button[type='submit']
结果：Form submitted / Received!
browser 评测：7/7 = 100%
```

## 环境

```text
APP 2.16.452
工具 30
warnings=[]
pending=0
余额 ¥7.96
```