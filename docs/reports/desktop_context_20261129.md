# 情境感知：SA 知道“现在在做什么”（2026-11-29）

## 工具
```text
desktop_context：
  foreground：title / pid / process / exe / rect
  cursor：x,y
  windows：可见窗口前 20 个（含是否前台）
  clipboard_head：剪贴板前 1000 字
  autonomy：state / goal / running
```

## 使用
```text
自然语言：“现在在做什么”、“当前窗口是什么”、“看看环境上下文”
规划器会直接选 desktop_context；
即使截图拍到 DSH，也能从进程/窗口/剪贴板/自主状态判断真实情境。
```

## 实测
```text
真实前台：app后端设计 — DeepSeek Harness
  process=DeepSeek Harness.exe，pid=9812
  可见窗口 6 个
  剪贴板与 autonomy 状态均返回
前台切到 Notepad 时：
  title=context_test.txt - Notepad，process=Notepad.exe
```

## 验收/测试
```text
desktop_context：ok=true
playbook：34 条 / desktop 23 / missing=[]
pytest：22 passed（action/playbook/mutual）
```

## 意义
```text
不再要求截图只拍 Notepad；
SA 先读情境，再决定行动/是否需要 UIA，
“拍到什么”不等于“知道发生了什么”。
```