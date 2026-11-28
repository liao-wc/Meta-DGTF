# SA 确定性浏览器流程工具（2026-11-28）

## 背景

自主目标里浏览器操作需要多步：打开→填表→点击→读取。
LLM planner 不稳定，fast_plan 递归又重复匹配 goto。

## 方案

```text
新增工具 browser_flow：
browser_flow{url, fill_selector, fill_text, click_selector, snapshot}
```

fast_plan 检测“打开 URL + 填写 #x 为 y + 点击 #z” → browser_flow。

## 实测

```text
elapsed：4.1s
ok：true
answer：浏览器流程完成
  SA Browser Test
  BROWSER_READY
  SUBMITTED:SA_GOAL
evidence：browser_goto / browser_fill / browser_click / browser_snapshot
```

## 意义

SA 能以单个确定性动作完成浏览器表单交互并读取结果，
不再依赖慢且不稳定的多步 LLM 规划。