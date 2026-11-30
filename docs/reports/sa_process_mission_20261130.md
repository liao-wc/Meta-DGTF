# 通用桌面 Mission：process_list（2026-11-30）

## 新增
```text
executor_port 新增只读动作 process_list：
  调 sa-desktop desktop_process，列出进程；
  加入 READ_ONLY_OPS，read-only 可执行。

autonomy_driver._inline_readonly_actions：
  目标含 进程列表/列出进程/看看进程/运行进程/有哪些进程 时，
  自动生成 process_list。
```

## 实测
```text
真实 mission：goal=列出当前运行的进程
  无 template/actions
  status=done，stop_reason=budget_steps
  输出进程列表（前30，含 pid）
```

## 当前
```text
App：2.16.175
warnings：[]
```