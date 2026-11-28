# GoalStore 并发审计与修复（2026-11-29）

## 修复范围

```text
finish / start / retry_or_fail：
  _xlock + reload 后再修改保存
next_ready / recover_stale / stats：
  新增 _xlocked()：跨进程锁 + 最新数据
```

## 验证

```text
goal store stale finish keeps goals PASS
goal store stale next_ready reloads PASS
BACKEND RESILIENCE PASS 71 / 0
5 连击 MCP 目标：5/5 done
```

## 影响

```text
避免执行器用旧 goals.json 覆盖 add 新目标，
也避免 next_ready 读到已结束目标的陈旧快照。
```