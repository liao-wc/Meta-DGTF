# MCP 吞吐脚本超时判定修正（2026-11-29）

## 问题

```text
负载下单个目标可能等待 >90s，
旧脚本提前超时，把最终 done 的目标误判为 pending（18/20）。
```

## 修复

```text
1. 不再对同一目标反复触发 run_once
2. 等全部 20 个目标 terminal，最长 6 分钟
3. 最终以 goals.json 实际状态判定
```

## 复验

```text
count：20
done：20 / 20
mcp_arm：20 / 20
avg_elapsed_ms：838.7
max_elapsed_ms：2121
ok：true
```