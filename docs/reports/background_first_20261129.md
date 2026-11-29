# 后台优先执行策略（2026-11-29）

## 策略写入
```text
tool_playbook principles：
  能后台就后台：UIA / 进程 / 文件 / COM / shell / HTTP 优先
  截图/录屏是证据与兜底，不是默认第一步

planner system prompt：
  默认后台优先；能 UIA/进程/文件/COM/shell/HTTP 完成，
  就不要前台截图或坐标点击；截图/录屏只作证据或回退。
```

## desktop_chain 改造
```text
先用 desktop_ui_get_text + desktop_context 做后台验证；
只有 UIA 拿不到 token 才退回 capture/OCR；
ok 条件：文件真实 + (UIA token 或 OCR/剪贴板) + context 可见窗口；
截图不再是硬前置。
```

## 实测
```text
UIA token：true
context_ok：true
background_verified：true
OCR：跳过（ocr_token=false）
desktop_chain：ok=true
```

## 其他
```text
desktop_context 新增：前台窗口/进程/pid/光标/可见窗口/剪贴板/自主状态；
用于判断“现在在做什么”，即使截图拍到 DSH 也不影响情境判断。
```