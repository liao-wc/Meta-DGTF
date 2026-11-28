# SA 自主浏览器流程目标（2026-11-28）

## 工具

`browser_flow{url, fill_selector, fill_text, click_selector, snapshot}`

## 端到端自主目标

```text
打开 file:///.../browser_click_test.html，
填写 #name 为 SA_GOAL2，点击 #go，并返回结果

status：done
attempts：1
answer：
  浏览器流程完成
  SA Browser Test
  BROWSER_READY
  Go
  SUBMITTED:SA_GOAL2
dnt_ok：true
observed：0..10（11/11）
```

## 修复

- browser_auto 默认 headless，使用匹配 Edge158 驱动。
- 浏览器 profile 改为进程级，清理残留自动化 Edge 进程。
- App 进程内 Selenium 偶发启动失败 → 干净子进程兜底执行。
- DNT 与 L5 将 browser_* 识别为实质证据。

## 复现

`scripts/browser_flow_worker.py`