# SA 自主 mission：run_cmd 只读白名单（Round 117，2026-11-30）

## 问题
```text
真实 git_check 模板 mission：
  read-only 权限直接拒绝 run_cmd
  → blocked，last_note=read_only_permission
```

## 修复
```text
executor_port 增加 READ_ONLY_CMD_PREFIXES：
  git status / rev-parse / ls-files / log / show / diff --stat/--name-only
  python/py/node --version
  read-only 权限只放 read_file 与这些纯只读命令；
  写文件、py_compile（会写 __pycache__）仍拒绝。
```

## 实测
```text
is_read_only_action：
  git status --short → true
  python -m py_compile → false
  read_file → true

真实 git_check mission：
  12.4s
  status=done，steps_done=1
  stop_reason=budget_steps
  last_note=actions:ok
```

## 边界
```text
只读权限仍然 fail-closed；写/删除/编译命令不放行。
普通模式未动。
```

## 当前
```text
App：2.16.174
warnings：[]
```