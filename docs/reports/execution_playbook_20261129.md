# 操作手册 + 执行前强制预检（2026-11-29）

## 1. 持久操作手册
```text
dgtf_memory/tool_playbook.json
  schema：meta_dgtf.tool_playbook.v1
  30 个工具/命令条目，含 purpose/args/examples/risk
  原则：UIA > SendInput > 进程/COM > 坐标 > OCR；
        命令行统一 desktop_run；截屏只兜底。
```

## 2. 规划器“熟记”
```text
action_governor._tool_playbook_hint() 读取手册，
每次规划把 30 条命令摘要注入 system prompt；
不是临时猜工具名。
```

## 3. 每次执行前强制预检
```text
handle() 在 _exec 前调用 _playbook_validate(proposal)：
  mcp_call 的桌面工具必须在手册中；
  desktop_ui_tree/get_text/set_text 必须带 title；
  set_text 必须带 text；ui_click 必须带 name/automation_id；
  desktop_run/pwsh/cmd 必须带 command；
  desktop_office app/action/path 必须合法；
  shell/file 核心工具映射到手册规则。

每次预检写审计事件：playbook_preflight（rule/ok/errors）。
不合格返回 playbook_rejected，不执行。
```

## 4. 实测
```text
有效：运行命令 python -c print(...)
  → 执行成功，审计 rule=desktop_run，ok=true
无效：调用 MCP 工具 sa-desktop.desktop_ui_get_text（无 title）
  → 拒绝：命令手册校验未通过，未执行：desktop_ui_get_text 缺少 title
```

## 5. 自然输出
```text
R68PWSH2：已执行 sa-desktop.desktop_pwsh：returncode=0；stdout=R68_PWSH_GOAL_OK
R68终端2：已执行 sa-desktop.desktop_run：returncode=0；stdout=R68_TERM_GOAL_OK
R68Office：已执行 sa-desktop.desktop_office：excel write：OK

不再输出双重转义的原始 JSON 堆。
```

## 6. 测试
```text
action_governor tests：18 passed（新增手册加载/预检拒绝）
```