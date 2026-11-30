# 通用桌面 Mission：window_list（Round 203，2026-11-30）

## 新增
```text
executor_port 新增只读动作 window_list：
  调 sa-desktop desktop_context，列出可见窗口；
  加入 READ_ONLY_OPS，read-only 可执行。

autonomy_driver._inline_readonly_actions：
  目标含 窗口列表/列出窗口/看看窗口/有哪些窗口 时，
  自动生成 window_list，不再走通用 LLM 规划。
```

## 实测
```text
真实 mission：goal=列出当前可见窗口标题
  无 template/actions
  12.3s
  status=done，steps_done=1
  stop_reason=budget_steps，last_note=actions:ok

输出：
  可见窗口 6 个：
  - app后端设计 — DeepSeek Harness
  - Example Domain 和另外 4 个页面 - Liao - Microsoft Edge
  - Windows 输入体验
  - Nahimic
  - Nahimic
  - Program Manager
```

## 测试
```text
test_executor_permission：6 passed（含 status_probe 只读断言）
```

## 当前
```text
App：2.16.175
warnings：[]
```