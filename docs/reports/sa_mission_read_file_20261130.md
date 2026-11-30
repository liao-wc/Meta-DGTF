# SA 自主 mission read_file 修复（Round 116，2026-11-30）

## 问题
```text
1. 真实（非 dry-run）mission 通用规划 50s 卡在 step0；
2. 显式只读动作 read_file 不在白名单；
3. read-only 权限把白名单动作全部拒绝，
   git_check 模板返回 read_only_permission。
```

## 修复
```text
executor_port：
  ACTION_OPS 增加 read_file；
  READ_ONLY_OPS=(read_file,)；
  read-only 只允许 read_file，其它动作仍拒绝；
  read_file 路径限制在工作区内，内容存 detail.content_head。
```

## 实测
```text
preview：ok=true，effect=read tmp/readonly_probe.txt (20 B)
真实 mission：
  启动 running
  12.7s 后 status=done，steps_done=1
  stop_reason=budget_steps
  last_note=actions:ok
```

## 边界
```text
只放开 read_file 只读动作；写/删除/命令仍受权限门约束。
普通模式未动。
```

## 当前
```text
App：2.16.174
warnings：[]
```