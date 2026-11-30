# 本地优先路由生效修复（2026-11-30）

## 问题
```text
.env 写了 DGTF_BUDGET_MODE=local_first，
但 App 进程没有导出该变量，
backend_dispatch 读 os.getenv 时看不到 → 实际仍是 balanced。
```

## 修复
```text
backend_dispatch 增加 _cfg()：
  进程环境优先；
  没有则读取工作区 .env；
  _mode / local_bonus 都改用它。
```

## 验证
```text
_cfg("DGTF_BUDGET_MODE") = local_first
_cfg("DGTF_LOCAL_BONUS") = 2.0

plan 对比：
  balanced:  remote → dsh → workbuddy_tools → engine → ...
  local_first: engine → mission → remote → dsh → ...
```