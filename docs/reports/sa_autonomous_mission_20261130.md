# App SA 自主循环 mission 验收（Round 115，2026-11-30）

## 任务
```text
POST /api/agent/mission
action=start
goal=只读检查 tmp 目录并汇总文件数量
max_steps=1，dry_run=true，plan_only=true
permission=read-only，allow_write=false
```

## 结果
```text
启动：ok=true，status=running
2–8s：running，step=0
10.1s：status=done，steps_done=1
stop_reason=budget_steps
last_note=dry:ok
plan_output=演练：只读检查 tmp 目录并汇总文件数量
goal_rounds.phase=complete，rounds_started=1
```

## 停止
```text
POST action=stop：ok=true
已完成后 stop 不报错；状态保持 done。
```

## 结论
```text
App 端可启动/轮询/停止 SA 自主循环；
dry-run + plan-only 不会改工作区。
普通模式未动。
```

## 当前
```text
App：2.16.174
warnings：[]
```