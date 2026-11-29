# MCP 20 连击脚本排队缺陷修复（2026-11-29）

## 问题

```text
旧脚本一次加入 20 个目标再等待，
极限并发下最后一个目标在脚本退出时仍未启动，
导致检查时 18/20 或 19/20。
```

## 修复

```text
改为逐目标串行：
  add_goal → run_once → 等 terminal → 下一个
pending/attempts=0 时补一次 run_once。
```

## 结果

```text
count：20
done：20 / 20
planner_arm：mcp 20/20
avg_elapsed_ms：1047.3
max_elapsed_ms：1937
全部 attempts 1
```

## 意义
```text
脚本检查与最终状态一致，不再把“排队未启动”误报为失败。
```