# 通用 Mission：system_probe（2026-11-30）

## 新增
```text
executor_port 新增只读动作 system_probe：
  psutil.cpu_percent(0.5)；
  virtual_memory used/total/percent；
  加入 READ_ONLY_OPS。

autonomy_driver inline planner：
  目标含 CPU/内存/资源使用/性能/负载 + 检查/查看/状态/使用 时自动生成。
```

## 实测
```text
goal=检查当前 CPU 和内存使用情况
  无 template/actions
  12.3s
  status=done，steps_done=1
  stop_reason=budget_steps，last_note=actions:ok
  last_output=CPU 使用率 42.7%；内存 20.84/31.88GB（65.4%）
```

## 当前
```text
App：2.16.175
warnings：[]
```