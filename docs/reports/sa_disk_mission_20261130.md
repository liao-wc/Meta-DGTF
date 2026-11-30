# 通用 Mission：disk_probe（2026-11-30）

## 新增
```text
executor_port 新增只读动作 disk_probe：
  shutil.disk_usage(root)；
  返回剩余/总容量/已用%；
  加入 READ_ONLY_OPS。

autonomy_driver._inline_readonly_actions：
  目标含 磁盘/空间/存储 + 剩余/检查/查看 时自动生成。
```

## 实测
```text
goal=检查系统磁盘剩余空间并报告
  无 template/actions
  12.4s
  status=done，steps_done=1
  stop_reason=budget_steps，last_note=actions:ok
  last_output=磁盘剩余 190.5GB / 总 343.3GB（已用 44.5%）
```

## 当前
```text
App：2.16.175
warnings：[]
```